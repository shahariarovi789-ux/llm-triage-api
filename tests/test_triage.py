import json
import os
import pytest
from fastapi.testclient import TestClient
from src.main import app
from src.llm.client import PROMPT_PATH, log_quarantine_record, strip_json_fences
from src.llm.schema import CategoryEnum, TriageResponse, UrgencyEnum

client = TestClient(app)


def test_root_endpoint():
    res = client.get("/")
    assert res.status_code == 200
    assert res.json()["name"] == "LLM Support Triage API"


def test_health_endpoint():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_triage_valid_request():
    payload = {"text": "I was double charged $99 on invoice #INV-4920 for my SaaS subscription."}
    res = client.post("/triage", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["category"] == "billing"
    assert data["urgency"] in ["high", "critical", "normal", "low"]
    assert data["suggested_team"] == "finance"
    assert 0.0 <= data["confidence"] <= 1.0
    assert isinstance(data["reason"], str) and len(data["reason"]) > 5
    assert isinstance(data["key_entities"], list)
    assert isinstance(data["needs_human_review"], bool)


def test_triage_validation_missing_text():
    res = client.post("/triage", json={})
    assert res.status_code == 400
    assert "text" in res.json()["error"].lower()


def test_triage_validation_empty_whitespace():
    res = client.post("/triage", json={"text": "     "})
    assert res.status_code == 400
    assert "empty" in res.json()["error"].lower()


def test_triage_validation_excessive_length():
    long_text = "a" * 2500
    res = client.post("/triage", json={"text": long_text})
    assert res.status_code == 400
    assert "2000" in res.json()["error"]


def test_strip_json_fences():
    raw_markdown = "```json\n{\"category\": \"bug\", \"urgency\": \"high\"}\n```"
    cleaned = strip_json_fences(raw_markdown)
    assert cleaned == "{\"category\": \"bug\", \"urgency\": \"high\"}"


def test_prompt_file_structure():
    assert os.path.exists(PROMPT_PATH)
    with open(PROMPT_PATH, "r", encoding="utf-8") as f:
        content = f.read()
    assert "Output JSON Schema" in content
    assert "Strict Rules" in content
    assert "When Unsure Instruction" in content
    assert "<example>" in content


def test_quarantine_logging_mechanism(tmp_path):
    user_text = "Corrupted text"
    raw_out = "Random invalid string not JSON"
    err = "ValidationError: Missing category"
    log_quarantine_record(user_text, raw_out, err, "triage-v1")
    quarantine_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs", "quarantine.jsonl")
    assert os.path.exists(quarantine_file)
    with open(quarantine_file, "r", encoding="utf-8") as f:
        lines = f.readlines()
    last_record = json.loads(lines[-1])
    assert last_record["input"] == user_text
    assert last_record["raw_model_output"] == raw_out
