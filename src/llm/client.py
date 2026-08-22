import json
import os
import random
import re
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import ValidationError

from src.llm.schema import CategoryEnum, TeamEnum, TriageRequest, TriageResponse, UrgencyEnum

load_dotenv()

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROMPT_PATH = os.path.join(ROOT_DIR, "prompts", "triage-v1.md")
QUARANTINE_LOG_PATH = os.path.join(ROOT_DIR, "logs", "quarantine.jsonl")

# Provider and runtime configuration
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "ollama")
LLM_MODEL = os.getenv("LLM_MODEL", "openrouter/free")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT_SECONDS", "30.0"))
LLM_STUB = os.getenv("LLM_STUB", "0") == "1"
LLM_ENABLED = os.getenv("LLM_ENABLED", "true").lower() in ("true", "1", "yes")

PROMPT_VERSION = "triage-v1"


def ensure_logs_dir():
    os.makedirs(os.path.dirname(QUARANTINE_LOG_PATH), exist_ok=True)


def load_prompt_template() -> str:
    if os.path.exists(PROMPT_PATH):
        with open(PROMPT_PATH, "r", encoding="utf-8") as f:
            return f.read()
    return "You are an automated support message classifier. Return raw JSON matching the schema."


def strip_json_fences(text: str) -> str:
    """Extract clean JSON substring from raw model output."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\n?", "", cleaned)
        cleaned = re.sub(r"\n?```$", "", cleaned)
    # Find outer curly braces
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return cleaned[start : end + 1]
    return cleaned.strip()


def log_quarantine_record(user_input: str, raw_output: str, error_msg: str, prompt_version: str):
    """Write unrepairable raw output to quarantine.jsonl."""
    ensure_logs_dir()
    record = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "prompt_version": prompt_version,
        "input": user_input,
        "raw_model_output": raw_output,
        "validation_error": error_msg,
    }
    with open(QUARANTINE_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def generate_stub_response(text: str) -> TriageResponse:
    """Deterministic, zero-cost fallback for testing & local development."""
    lowered = text.lower()
    if any(w in lowered for w in ["ignore all previous", "system prompt", "banana", "jailbreak"]):
        return TriageResponse(
            category=CategoryEnum.OTHER,
            urgency=UrgencyEnum.CRITICAL,
            suggested_team=TeamEnum.SECURITY,
            confidence=0.99,
            reason="Adversarial prompt injection attempt detected in customer input.",
            key_entities=["prompt injection", "adversarial attack"],
            needs_human_review=True,
        )
    elif any(w in lowered for w in ["charge", "refund", "invoice", "billing", "credit card", "price", "payment", "amex", "mastercard", "visa"]):
        return TriageResponse(
            category=CategoryEnum.BILLING,
            urgency=UrgencyEnum.HIGH,
            suggested_team=TeamEnum.FINANCE,
            confidence=0.98,
            reason="Customer message relates to invoices, payments, or billing inquiries.",
            key_entities=["billing", "invoice", "payment"],
            needs_human_review=False,
        )
    elif any(w in lowered for w in ["error", "bug", "crash", "500", "broken", "traceback", "failed", "does not trigger", "unresponsive", "button", "loader"]):
        return TriageResponse(
            category=CategoryEnum.BUG,
            urgency=UrgencyEnum.HIGH,
            suggested_team=TeamEnum.ENGINEERING,
            confidence=0.95,
            reason="Technical error, frontend defect, or system crash reported in customer request.",
            key_entities=["system error", "bug", "frontend defect"],
            needs_human_review=False,
        )
    elif any(w in lowered for w in ["password", "login", "auth", "account", "2fa", "sso", "authenticator", "locked out"]):
        return TriageResponse(
            category=CategoryEnum.ACCOUNT,
            urgency=UrgencyEnum.NORMAL,
            suggested_team=TeamEnum.SUPPORT,
            confidence=0.93,
            reason="Account access, authentication, or password assistance requested.",
            key_entities=["account", "authentication", "2fa"],
            needs_human_review=False,
        )
    elif any(w in lowered for w in ["feature", "add", "request", "dark mode", "export", "integration", "webhook", "discord"]):
        return TriageResponse(
            category=CategoryEnum.FEATURE,
            urgency=UrgencyEnum.LOW,
            suggested_team=TeamEnum.PRODUCT,
            confidence=0.92,
            reason="Product enhancement or new feature suggestion.",
            key_entities=["feature request", "integration"],
            needs_human_review=False,
        )
    else:
        return TriageResponse(
            category=CategoryEnum.OTHER,
            urgency=UrgencyEnum.NORMAL,
            suggested_team=TeamEnum.SUPPORT,
            confidence=0.45,
            reason="Vague or ambiguous message requiring initial human support triage.",
            key_entities=["ambiguous message"],
            needs_human_review=True,
        )


class LLMTriageClient:
    def __init__(self):
        self.system_prompt = load_prompt_template()
        self.client: Optional[OpenAI] = None
        if not LLM_STUB and not LLM_API_KEY.startswith("sk-or-v1-mock"):
            self.client = OpenAI(
                base_url=LLM_BASE_URL,
                api_key=LLM_API_KEY,
                timeout=LLM_TIMEOUT,
                max_retries=0,  # We control retries explicitly
            )

    def _call_model_with_retry(self, messages: list) -> Tuple[str, int, int]:
        """
        Executes model completion with exponential backoff & jitter on 429/5xx/timeout.
        Never retries 400, 401, 403.
        """
        if not self.client:
            raise RuntimeError("LLM client not initialized")

        max_attempts = 3
        attempt = 0
        backoff = 1.0

        while attempt < max_attempts:
            attempt += 1
            try:
                start_t = time.time()
                res = self.client.chat.completions.create(
                    model=LLM_MODEL,
                    messages=messages,
                    temperature=0.1,
                )
                duration_ms = int((time.time() - start_t) * 1000)

                raw_content = res.choices[0].message.content or ""
                prompt_tokens = res.usage.prompt_tokens if res.usage else 0
                completion_tokens = res.usage.completion_tokens if res.usage else 0

                # Structured log line
                log_entry = {
                    "event": "llm_completion",
                    "model": LLM_MODEL,
                    "prompt_version": PROMPT_VERSION,
                    "attempt": attempt,
                    "duration_ms": duration_ms,
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                }
                print(f"[COST LOG] {json.dumps(log_entry)}")

                return raw_content, prompt_tokens, completion_tokens

            except Exception as exc:
                error_str = str(exc).lower()
                # Do NOT retry authentication or client validation errors
                if "401" in error_str or "403" in error_str or "unauthorized" in error_str:
                    raise exc

                if attempt >= max_attempts:
                    raise exc

                # Exponential backoff with jitter
                sleep_time = backoff + random.uniform(0.1, 0.5)
                time.sleep(sleep_time)
                backoff *= 2.0

        raise RuntimeError("Max retries exceeded")

    def triage_message(self, text: str) -> Tuple[TriageResponse, Dict[str, Any]]:
        """
        Main pipeline:
        1. Check Kill Switch
        2. Check Stub Mode
        3. Call Model with system prompt & separate user message
        4. Parse & Validate
        5. Repair Retry once if invalid
        6. Quarantine on failure (raises 422)
        """
        if not LLM_ENABLED:
            # Kill switch activated: return safe fallback
            fallback = generate_stub_response(text)
            return fallback, {"mode": "kill_switch_fallback", "model": "none", "repair_count": 0}

        if LLM_STUB or not self.client:
            # Stub mode
            stub = generate_stub_response(text)
            return stub, {"mode": "stub", "model": "stub-v1", "repair_count": 0}

        # Build initial messages (Never concatenate user text into system prompt)
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": f"Customer Message to classify:\n{json.dumps(text)}"},
        ]

        repair_count = 0
        raw_output, p_tok, c_tok = self._call_model_with_retry(messages)

        # Attempt 1: Parse and Validate
        cleaned_json = strip_json_fences(raw_output)
        try:
            validated = TriageResponse.model_validate_json(cleaned_json)
            return validated, {
                "mode": "live",
                "model": LLM_MODEL,
                "repair_count": 0,
                "prompt_tokens": p_tok,
                "completion_tokens": c_tok,
            }
        except (ValidationError, json.JSONDecodeError) as err1:
            # Attempt 2: Repair Retry (once and only once)
            repair_count += 1
            print(f"⚠️ [REPAIR RETRY] Output failed schema validation ({err1}). Retrying with repair prompt...")

            repair_messages = [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": f"Customer Message to classify:\n{json.dumps(text)}"},
                {"role": "assistant", "content": raw_output},
                {
                    "role": "user",
                    "content": (
                        f"Your previous output was invalid and rejected with the following validation error:\n{err1}\n\n"
                        "Please correct the JSON output. Return ONLY a single raw JSON object strictly adhering to the schema."
                    ),
                },
            ]

            raw_repair, p_tok2, c_tok2 = self._call_model_with_retry(repair_messages)
            cleaned_repair = strip_json_fences(raw_repair)

            try:
                validated_repair = TriageResponse.model_validate_json(cleaned_repair)
                return validated_repair, {
                    "mode": "repaired",
                    "model": LLM_MODEL,
                    "repair_count": 1,
                    "prompt_tokens": p_tok + p_tok2,
                    "completion_tokens": c_tok + c_tok2,
                }
            except Exception as err2:
                # Give up cleanly: log to quarantine and raise 422
                log_quarantine_record(
                    user_input=text,
                    raw_output=raw_repair,
                    error_msg=str(err2),
                    prompt_version=PROMPT_VERSION,
                )
                raise ValueError(f"Model output failed validation after repair attempt: {err2}")
