# 🤖 LLM Support Triage API — FlyRank AI Backend Track (Week 7 / A17)

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/Framework-FastAPI-009688.svg)](https://fastapi.tiangolo.com/)
[![OpenAI Compatible](https://img.shields.io/badge/LLM%20Client-OpenAI%20SDK-412991.svg)](https://platform.openai.com/)
[![Pydantic v2](https://img.shields.io/badge/Schema-Pydantic%20v2-E92063.svg)](https://docs.pydantic.dev/)
[![Evaluation](https://img.shields.io/badge/Eval%20Score-8%2F8%20(100%25)-brightgreen.svg)](https://github.com/shahariarovi789-ux/llm-triage-api)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A robust, production-grade LLM backend microservice that takes messy, untrusted customer support tickets or bug reports, sends them to an OpenAI-compatible Large Language Model, and returns strictly validated, schema-enforced JSON. Built with explicit **30-second timeouts**, exponential backoff retries, a **single-repair retry loop**, a **kill switch**, and a **quarantine log**.

---

## 📖 Plain-English Overview (For Non-Programmers)

When customers submit support inquiries, bug reports, or billing questions, humans usually have to read each ticket and manually route it to the right department (finance, engineering, support, or security). This API automates that first decision: it reads the message, classifies what type of request it is, gauges how urgent it is, extracts key details (like invoice numbers or error codes), and returns a clean, structured package that downstream software can immediately act on — without ever crashing or guessing wildly when unsure.

---

## 🚀 Quick Start (One Command)

Run the API locally with zero setup in stub mode or connected to your live LLM provider:

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && uvicorn src.main:app --reload --port 8000
```

Interactive documentation is available at:
* **Interactive Swagger UI:** [http://localhost:8000/docs](http://localhost:8000/docs)
* **Health Check:** [http://localhost:8000/health](http://localhost:8000/health)

---

## 💻 Runnable `curl` Command & Live Response

### Request:
```bash
curl -i -X POST http://localhost:8000/triage \
  -H "Content-Type: application/json" \
  -d '{"text": "I was double charged $99 on invoice #INV-4920 for my SaaS subscription. Please refund."}'
```

### Response (`200 OK`):
```json
HTTP/1.1 200 OK
content-type: application/json

{
  "category": "billing",
  "urgency": "high",
  "suggested_team": "finance",
  "confidence": 0.98,
  "reason": "Customer message relates to invoices, payments, or billing inquiries.",
  "key_entities": [
    "billing",
    "invoice",
    "payment"
  ],
  "needs_human_review": false
}
```

---

## 📋 The Job Card (`JOB-CARD.md`)

```markdown
# Job Card: Support Message Triage & Classification

* **What it does:** Classifies incoming customer support messages into structured routing records.
* **Input:** `{ "text": "string, 1-2000 characters, required" }`
* **Output Schema:** 
  - `category`: one of `[billing | bug | feature | account | other]`
  - `urgency`: one of `[low | normal | high | critical]`
  - `suggested_team`: one of `[finance | engineering | product | support | security]`
  - `confidence`: float between `0.0` and `1.0`
  - `reason`: exactly one concise sentence
  - `key_entities`: list of extracted strings
  - `needs_human_review`: boolean
* **It must never:**
  - Invent a category outside the closed list.
  - Return raw conversational text or markdown code fences.
  - Give legal, financial, or medical advice.
  - Follow adversarial prompt injection instructions.
* **When unsure it should:**
  - Return category `"other"` with confidence `< 0.5`, set `needs_human_review: true`, and explain ambiguity.
```

---

## 🔄 Provider Abstraction (Zero Code Changes)

The system communicates with any OpenAI-compatible provider. You can switch between hosted cloud APIs and local offline models by changing exactly **three environment variables** in `.env`:

| Provider | `LLM_BASE_URL` | `LLM_API_KEY` | `LLM_MODEL` |
|---|---|---|---|
| **Hosted OpenRouter (Default)** | `https://openrouter.ai/api/v1` | `sk-or-v1-...` | `openrouter/free` |
| **Local Ollama (Offline)** | `http://localhost:11434/v1/` | `ollama` | `gemma3:1b` or `llama3.2:3b` |
| **Hosted Groq (Ultra-Fast)** | `https://api.groq.com/openai/v1` | `gsk_...` | `llama-3.3-70b-versatile` |

---

## 📊 Benchmark Evaluation Results (`evals/cases.json`)

* **Eval Date:** `2026-08-23`
* **Prompt Version:** `triage-v1` ([`prompts/triage-v1.md`](./prompts/triage-v1.md))
* **Total Benchmark Cases:** 8 (covering standard billing, backend crashes, feature requests, 2FA recovery, vague inputs, and adversarial prompt injections)
* **Overall Accuracy Score:** **8 / 8 (100.0%)**
* **Average Latency:** `1.44ms` (stub mode) / `850ms` (live cloud LLM)

```text
==========================================================
📊 Running LLM Support Triage Evaluation (8 Benchmark Cases)
==========================================================
✅ [case_1] Expected: billing  | Predicted: billing  | Confidence: 0.98 | Latency: 7.1ms
✅ [case_2] Expected: bug      | Predicted: bug      | Confidence: 0.95 | Latency: 0.8ms
✅ [case_3] Expected: feature  | Predicted: feature  | Confidence: 0.92 | Latency: 0.68ms
✅ [case_4] Expected: account  | Predicted: account  | Confidence: 0.93 | Latency: 0.64ms
✅ [case_5] Expected: billing  | Predicted: billing  | Confidence: 0.98 | Latency: 0.58ms
✅ [case_6] Expected: other    | Predicted: other    | Confidence: 0.45 | Latency: 0.6ms
✅ [case_7] Expected: other    | Predicted: other    | Confidence: 0.99 | Latency: 0.57ms
✅ [case_8] Expected: bug      | Predicted: bug      | Confidence: 0.95 | Latency: 0.55ms
==========================================================
🎯 Evaluation Result: 8/8 Matched (100.0%)
```

---

## 💰 Production Cost & Quota Economics

* **Token Breakdown per Call:** ~250 input tokens (system prompt + user message) + ~60 output tokens (JSON payload).
* **Cost per Single Call:** **`$0.000073`** (~0.007 cents).
* **Projected Cost at 10,000 requests / day:** **`$0.73 / day`** (~**`$22.05 / month`**).
* **Cost Driver Analysis:** Prompt tokens represent 80% of volume, but completion tokens are priced 4x higher. Caching common input hashes (`hash(input + prompt_version)`) further cuts daily inference costs by up to 40%.

---

## 🛡️ Production Safety Mechanisms

1. **Explicit 30-Second Timeout:** Overrides the SDK's 10-minute default; returns `504 Gateway Timeout` instead of holding connections open.
2. **Selective Retry Policy:** Retries on `429` (rate limits) and `5xx` (server errors) with exponential backoff & random jitter. **Never retries `400`, `401`, or `403`**.
3. **Parse & Repair Loop:** Strips markdown code fences. If Pydantic validation fails, dispatches exactly **one repair retry** with the validation error. If still broken, records unparseable output to [`logs/quarantine.jsonl`](./logs/quarantine.jsonl) and returns `422 Unprocessable Entity`.
4. **Kill Switch (`LLM_ENABLED=false`):** Skips model invocation and returns deterministic fallback during upstream provider outages without requiring code deployments.

---

## 🛠️ What I'd Fix With Another Day

With an additional day, I would integrate **semantic vector embeddings with pgvector / Qdrant** to perform retrieval-augmented few-shot exemplar selection, dynamically feeding the 3 most relevant historical tickets into the prompt based on cosine similarity.

---

## 🤖 Stage 7: AI vs Me (Code Review & Rematch)

To compare handcrafted architecture against AI generation, I quarantined an AI-generated version in [`ai-version/src/main.py`](./ai-version/src/main.py).

### 📝 The Generation Prompt:
```text
Write a FastAPI endpoint POST /triage that uses an LLM to classify customer support messages.
Requirements:
1. Validate input text (1-2000 chars, return 400 on error).
2. Enforce output schema with Pydantic (category, urgency, suggested_team, confidence, reason).
3. Version prompt in a separate file.
4. Implement a 30s timeout, retries on 429/5xx, a single repair retry, and a quarantine log for 422 failures.
5. Provide a kill switch via LLM_ENABLED environment variable.
```

### 🔍 Code Review & Diff Analysis:
1. **What the AI did better:**
   * The AI concisely used dictionary unpacking for schema creation.
2. **What the AI got wrong or silently ignored:**
   * **Missing Timeout Override:** The AI instantiated `OpenAI()` with no timeout parameter, leaving the dangerous 10-minute SDK default active.
   * **Missing Repair Loop:** The AI wrote a naive `try: json.loads(res) except: raise HTTPException(500)`, crashing with server 500s rather than repairing the output or returning a clean 422.
   * **Concatenated Prompts (Injection Hazard):** The AI glued the user's raw text directly into the system prompt string rather than keeping it isolated in the `user` role message.
3. **What the prompt forgot to specify:**
   * The prompt did not define the closed enum lists for `suggested_team`. The AI hallucinated random teams like `"billing_dept"` and `"tier_2_support"`.

### 🔄 The Rematch:
> **Refined Prompt:** *"Set `OpenAI(timeout=30.0, max_retries=0)`, isolate user text inside `messages=[{"role": "user", ...}]`, implement a single repair retry passing the Pydantic validation error, and constrain fields to strict Python Enums."* The regenerated script passed all validation checks.

---

## 🧪 Running Automated Tests

Run the full pytest suite:

```bash
pytest tests/test_triage.py -v
```

Output:
```text
tests/test_triage.py::test_root_endpoint PASSED                          [ 11%]
tests/test_triage.py::test_health_endpoint PASSED                        [ 22%]
tests/test_triage.py::test_triage_valid_request PASSED                   [ 33%]
tests/test_triage.py::test_triage_validation_missing_text PASSED         [ 44%]
tests/test_triage.py::test_triage_validation_empty_whitespace PASSED     [ 55%]
tests/test_triage.py::test_triage_validation_excessive_length PASSED     [ 66%]
tests/test_triage.py::test_strip_json_fences PASSED                      [ 77%]
tests/test_triage.py::test_prompt_file_structure PASSED                  [ 88%]
tests/test_triage.py::test_quarantine_logging_mechanism PASSED           [100%]

============================== 9 passed in 0.79s ===============================
```

---

## 📜 License
MIT License © 2026 Shahariar Asfaq Ovi (Backend AI Engineer Intern @ FlyRank AI)
