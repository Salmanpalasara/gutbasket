"""Offline unit checks for Part B retrieval, Hinglish expansion, routing, and caching."""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from part_b.improved import (
    answer,
    choose_model,
    is_order_status_query,
    load_kb_entries,
    retrieve_top_kb,
)


def run_checks() -> None:
    entries = load_kb_entries()
    assert len(entries) == 18, f"Expected 18 KB entries, got {len(entries)}"

    questions = [
        q.strip()
        for q in (ROOT_DIR / "eval" / "questions.txt").read_text(encoding="utf-8").splitlines()
        if q.strip()
    ]
    assert len(questions) == 15, f"Expected 15 questions, got {len(questions)}"

    print("Checking BM25 top-3 retrieval & routing across all 15 questions:")
    for idx, q in enumerate(questions, 1):
        skip = is_order_status_query(q)
        kb_snippet, score = retrieve_top_kb(q, entries, top_k=3)
        model = "SKIP_LLM" if skip else choose_model(q, score)
        matched_ids = [line.split(": ")[1] for line in kb_snippet.splitlines() if line.startswith("id: ")]
        print(f"{idx:02d}. [{model:22s}] score={score:.2f} kb={matched_ids} | {q}")

    # Verify Hinglish Q13 retrieves storage (kb-001 / kb-008)
    kb_q13, _ = retrieve_top_kb("cold brew kitne din chalega?", entries, top_k=3)
    assert "kb-001" in kb_q13, f"Expected kb-001 in Q13 retrieval, got:\n{kb_q13}"

    # Verify Hinglish Q14 retrieves instant coffee (kb-006) and COD (kb-018)
    kb_q14, _ = retrieve_top_kb("bhaiya instant coffee kaise banate hain aur COD available hai kya?", entries, top_k=3)
    assert "kb-006" in kb_q14 and "kb-018" in kb_q14, f"Expected kb-006 & kb-018 in Q14 retrieval, got:\n{kb_q14}"

    # Verify off-topic Q11 returns zero overlap
    kb_q11, score_q11 = retrieve_top_kb("Who won the IPL?", entries, top_k=3)
    assert score_q11 == 0.0, f"Expected 0 score for IPL question, got {score_q11}"

    # Verify deterministic order-status skip + cache hit without API call
    r1 = answer("My order hasn't arrived yet. Can you check where it is?")
    assert r1["route"] == "skipped_llm_order_status" and r1["input_tokens"] == 0
    r2 = answer("My order hasn't arrived yet! Can you check where it is?")
    assert r2["route"] == "cache_hit" and r2["input_tokens"] == 0

    print("\nAll Part B offline retrieval, routing, skip, and cache checks PASSED.")


if __name__ == "__main__":
    run_checks()
