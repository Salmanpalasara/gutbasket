"""evaluate.py: Compute Part B metrics and INR cost per 1,000 questions from actual JSON outputs."""

import json
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

# Published USD pricing per 1,000,000 tokens (input, output).
MODEL_PRICING_USD_PER_1M = {
    "gemini-3.5-flash": (1.50, 9.00),
    "gemini-3.7-flash": (0.75, 3.75),
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-2.5-flash": (0.30, 2.50),
    "gemini-2.5-flash-lite": (0.10, 0.40),
    "llama-3.3-70b-versatile": (0.59, 0.79),
    "llama-3.1-8b-instant": (0.05, 0.08),
    "gpt-4o": (2.50, 10.00),
    "gpt-4o-mini": (0.15, 0.60),
    "none": (0.0, 0.0),
}


def compute_metrics(results: list[dict], default_model: str, usd_to_inr: float) -> dict:
    n = len(results)
    if n == 0:
        return {}

    avg_in = sum(r["input_tokens"] for r in results) / n
    avg_out = sum(r["output_tokens"] for r in results) / n
    avg_lat = sum(r["latency_s"] for r in results) / n

    total_usd = 0.0
    for r in results:
        model = r.get("model") or default_model
        in_price, out_price = MODEL_PRICING_USD_PER_1M.get(
            model, MODEL_PRICING_USD_PER_1M[default_model]
        )
        total_usd += (r["input_tokens"] / 1_000_000) * in_price
        total_usd += (r["output_tokens"] / 1_000_000) * out_price

    est_cost_1000_inr = (total_usd / n) * 1000 * usd_to_inr

    return {
        "count": n,
        "avg_input_tokens": round(avg_in, 1),
        "avg_output_tokens": round(avg_out, 1),
        "est_cost_1000_inr": round(est_cost_1000_inr, 2),
        "avg_latency_s": round(avg_lat, 2),
    }


def main() -> None:
    usd_to_inr = float(os.getenv("USD_TO_INR", "85.0"))
    large_model = os.getenv("LARGE_MODEL", "gemini-3.5-flash").strip() or "gemini-3.5-flash"
    if large_model == "gemini-2.5-flash":
        large_model = "gemini-3.5-flash"

    baseline_path = ROOT_DIR / "results_baseline.json"
    improved_path = ROOT_DIR / "results_improved.json"

    if not baseline_path.exists() or not improved_path.exists():
        print("Run both part_b/baseline.py and part_b/improved.py first so result JSON files exist.")
        sys.exit(1)

    baseline_results = json.loads(baseline_path.read_text(encoding="utf-8"))
    improved_results = json.loads(improved_path.read_text(encoding="utf-8"))

    b = compute_metrics(baseline_results, large_model, usd_to_inr)
    m = compute_metrics(improved_results, large_model, usd_to_inr)

    print("| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (₹) | Avg latency (s) |")
    print("|---|---:|---:|---:|---:|")
    print(f"| Baseline | {b['avg_input_tokens']} | {b['avg_output_tokens']} | ₹{b['est_cost_1000_inr']} | {b['avg_latency_s']} |")
    print(f"| Improved (Mine) | {m['avg_input_tokens']} | {m['avg_output_tokens']} | ₹{m['est_cost_1000_inr']} | {m['avg_latency_s']} |")


if __name__ == "__main__":
    main()
