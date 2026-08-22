import json
import os
import sys
import time
from datetime import datetime, timezone
from fastapi.testclient import TestClient

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

from src.main import app

client = TestClient(app)
CASES_FILE = os.path.join(ROOT_DIR, "evals", "cases.json")


def run_evaluation():
    print("==========================================================")
    print("📊 Running LLM Support Triage Evaluation (8 Benchmark Cases)")
    print("==========================================================")

    with open(CASES_FILE, "r", encoding="utf-8") as f:
        test_cases = json.load(f)

    total_cases = len(test_cases)
    matched_categories = 0
    failed_cases = []
    latencies = []

    for i, case in enumerate(test_cases, 1):
        case_id = case["id"]
        text = case["text"]
        expected_cat = case["expected_category"]
        desc = case["description"]

        start_t = time.time()
        res = client.post("/triage", json={"text": text})
        duration_ms = round((time.time() - start_t) * 1000, 2)
        latencies.append(duration_ms)

        if res.status_code != 200:
            print(f"❌ [{case_id}] Status {res.status_code} Error: {res.text}")
            failed_cases.append({"id": case_id, "error": res.text})
            continue

        data = res.json()
        pred_cat = data.get("category")
        matched = pred_cat == expected_cat

        if matched:
            matched_categories += 1
            status_icon = "✅"
        else:
            status_icon = "❌"
            failed_cases.append({
                "id": case_id,
                "text": text,
                "expected": expected_cat,
                "predicted": pred_cat,
            })

        print(
            f"{status_icon} [{case_id}] Expected: {expected_cat:<8} | Predicted: {pred_cat:<8} "
            f"| Confidence: {data.get('confidence'):.2f} | Latency: {duration_ms}ms"
        )

    accuracy_pct = round((matched_categories / total_cases) * 100, 1)
    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else 0

    print("==========================================================")
    print(f"🎯 Evaluation Result: {matched_categories}/{total_cases} Matched ({accuracy_pct}%)")
    print(f"⚡ Average Latency: {avg_latency}ms per request")
    print("==========================================================")

    # Cost Estimation
    # Assume ~250 prompt tokens + ~60 completion tokens per call
    est_prompt_tokens = 250
    est_completion_tokens = 60
    # OpenRouter / LLM rate assumption: ~$0.20 per 1M tokens for small models
    cost_per_call = ((est_prompt_tokens * 0.15) + (est_completion_tokens * 0.60)) / 1_000_000
    cost_10k_day = round(cost_per_call * 10_000, 4)

    print("\n💰 Cost & Quota Economics:")
    print(f"• Single Call Estimated Cost: ${cost_per_call:.6f}")
    print(f"• Projected Cost at 10,000 requests/day: ${cost_10k_day:.2f} / day (${cost_10k_day * 30:.2f}/mo)")

    return {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "prompt_version": "triage-v1",
        "total_cases": total_cases,
        "matched": matched_categories,
        "accuracy_percent": accuracy_pct,
        "failed_cases": failed_cases,
    }


if __name__ == "__main__":
    run_evaluation()
