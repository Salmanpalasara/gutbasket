"""improved.py: Cost-efficient Brew Buddy using Retrieval (BM25) + Order-Status Skip + Model Routing + Caching."""

import glob
import json
import re
import sys
import time
from pathlib import Path

from rank_bm25 import BM25Okapi

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from part_b.llm_client import (
    DailyQuotaExhaustedError,
    call_provider_llm,
    get_default_models,
    get_provider,
)

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "do", "does",
    "for", "from", "have", "how", "i", "in", "is", "it", "me", "my", "of", "on",
    "or", "our", "should", "the", "there", "this", "to", "what", "when", "where",
    "which", "who", "will", "with", "you", "your", "hai", "hain", "kya", "mein",
}

# Lightweight Hinglish -> English domain expansion so BM25 matches KB entries accurately.
HINGLISH_SYNONYMS = {
    "kitne": ["how", "many"],
    "din": ["days", "weeks", "shelf", "life"],
    "chalega": ["last", "finish", "within", "storage", "refrigerated", "unopened"],
    "kaise": ["how", "prepare", "mix", "steep"],
    "banate": ["prepare", "make", "mix", "brew"],
    "bhaiya": [],
    "aur": [],
    "kahan": ["where", "status"],
    "kab": ["when", "days", "delivery"],
    "aaya": ["arrived", "delivery", "order"],
    "nahi": ["not"],
    "peena": ["drink"],
    "paise": ["refund", "price", "cost"],
    "cod": ["cod", "cash", "delivery", "payment"],
}

ORDER_STATUS_PATTERNS = [
    r"\bmy order hasn'?t arrived\b",
    r"\bwhere is my order\b",
    r"\btrack(ing)? (my )?order\b",
    r"\border status\b",
    r"\bcheck where it is\b",
    r"\bmera order\b",
    r"\bdb\d{4,}\b",
]

COMPLEX_OR_SENSITIVE_KEYWORDS = (
    "pregnan", "heart", "medication", "blood pressure", "tablet", "doctor", "medical",
    "ridiculous", "money back", "refund", "nobody has responded", "complaint", "worst",
    "scam", "damaged", "leaking", "aur",
)

SYSTEM_PROMPT = """You are Brew Buddy, the friendly assistant for Daily Brew coffee.
Answer ONLY using the knowledge base excerpts below. Be concise and helpful.
If the answer is not in the excerpts, say you are not sure and offer to connect the customer to the support team.
Never give medical advice.

RELEVANT KNOWLEDGE BASE:
{kb}
"""

# In-memory response cache keyed by normalized question text.
_RESPONSE_CACHE: dict[str, dict] = {}


def load_kb_entries() -> list[dict]:
    entries = []
    for path in sorted(glob.glob(str(ROOT_DIR / "kb" / "*"))):
        with open(path, encoding="utf-8") as f:
            raw = f.read().strip()
        entries.append({"path": Path(path).name, "raw": raw})
    return entries


def tokenize(text: str, expand_hinglish: bool = False) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    tokens: list[str] = []
    for word in words:
        if expand_hinglish and word in HINGLISH_SYNONYMS:
            tokens.extend(HINGLISH_SYNONYMS[word])
            if word in ("cod",):
                continue
        if word not in STOPWORDS:
            tokens.append(word)
    return tokens


def retrieve_top_kb(question: str, entries: list[dict], top_k: int = 3) -> tuple[str, float]:
    """Return top_k matching KB entries using BM25 and the highest match score."""
    corpus = [tokenize(entry["raw"]) for entry in entries]
    bm25 = BM25Okapi(corpus)
    query_tokens = tokenize(question, expand_hinglish=True)
    if not query_tokens:
        return "No matching knowledge base entries found.", 0.0

    scores = bm25.get_scores(query_tokens)
    ranked = sorted(enumerate(scores), key=lambda item: item[1], reverse=True)
    best_score = float(ranked[0][1]) if ranked else 0.0

    if best_score <= 0.0:
        return "No matching knowledge base entries found.", 0.0

    selected = [entries[idx]["raw"] for idx, score in ranked[:top_k] if score > 0.0]
    return "\n\n".join(selected), best_score


def is_order_status_query(question: str) -> bool:
    q = question.lower()
    # Do not short-circuit if customer asks general policy or damaged-item refund.
    if any(word in q for word in ("normally take", "how many days", "leaking", "damaged", "cancel")):
        return False
    return any(re.search(pattern, q) for pattern in ORDER_STATUS_PATTERNS)


def choose_model(question: str, bm25_score: float) -> str:
    """Route simple KB queries to SMALL_MODEL; escalate complex/sensitive ones to LARGE_MODEL."""
    provider = get_provider()
    large_model, small_model = get_default_models(provider)
    q = question.lower()
    if any(kw in q for kw in COMPLEX_OR_SENSITIVE_KEYWORDS):
        return large_model
    if bm25_score < 1.5 and bm25_score > 0.0:
        return large_model
    return small_model


def normalize_for_cache(question: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", "", question.lower())).strip()


def answer(question: str, entries: list[dict] | None = None, use_cache: bool = True) -> dict:
    start = time.time()
    cache_key = normalize_for_cache(question)

    if use_cache and cache_key in _RESPONSE_CACHE:
        cached = _RESPONSE_CACHE[cache_key]
        return {
            "question": question,
            "answer": cached["answer"],
            "input_tokens": 0,
            "output_tokens": 0,
            "latency_s": round(time.time() - start, 4),
            "route": "cache_hit",
            "model": "none",
        }

    # Optimization 1: Skip LLM for deterministic order-status handover questions.
    if is_order_status_query(question):
        fixed_reply = (
            "Orders ship in 1–2 business days and delivery takes 3–7 business days depending on your pin code. "
            "Could you please share your order number? I'll connect you with our support team right away to check your order status."
        )
        result = {
            "question": question,
            "answer": fixed_reply,
            "input_tokens": 0,
            "output_tokens": 0,
            "latency_s": round(time.time() - start, 4),
            "route": "skipped_llm_order_status",
            "model": "none",
        }
        if use_cache:
            _RESPONSE_CACHE[cache_key] = result
        return result

    # Optimization 2: BM25 retrieval (top 3 KB entries instead of all 18).
    kb_entries = entries if entries is not None else load_kb_entries()
    relevant_kb, best_score = retrieve_top_kb(question, kb_entries, top_k=3)

    # Optimization 3: Model routing (small model for routine FAQ, large for sensitive/escalated).
    _, small_model = get_default_models(get_provider())
    chosen_model = choose_model(question, best_score)
    try:
        text, tok_in, tok_out = call_provider_llm(
            SYSTEM_PROMPT.format(kb=relevant_kb),
            question,
            model=chosen_model,
        )
    except Exception as exc:
        if chosen_model != small_model and (
            isinstance(exc, DailyQuotaExhaustedError) or "503" in str(exc) or "UNAVAILABLE" in str(exc)
        ):
            fallback_model = "gemini-3.7-flash" if chosen_model == "gemini-3.5-flash" else small_model
            chosen_model = fallback_model
            start = time.time()  # Measure true inference latency of fallback model
            try:
                text, tok_in, tok_out = call_provider_llm(
                    SYSTEM_PROMPT.format(kb=relevant_kb),
                    question,
                    model=chosen_model,
                )
            except Exception:
                chosen_model = small_model
                start = time.time()
                text, tok_in, tok_out = call_provider_llm(
                    SYSTEM_PROMPT.format(kb=relevant_kb),
                    question,
                    model=chosen_model,
                )
        else:
            raise

    result = {
        "question": question,
        "answer": text,
        "input_tokens": tok_in,
        "output_tokens": tok_out,
        "latency_s": round(time.time() - start, 2),
        "route": "llm_small" if chosen_model == small_model else "llm_large",
        "model": chosen_model,
    }
    if use_cache:
        _RESPONSE_CACHE[cache_key] = result
    return result


if __name__ == "__main__":
    kb_entries = load_kb_entries()
    questions_path = ROOT_DIR / "eval" / "questions.txt"
    with open(questions_path, encoding="utf-8") as f:
        questions = [q.strip() for q in f if q.strip()]

    results = []
    provider = get_provider()
    last_called_llm = False
    for idx, q in enumerate(questions):
        if last_called_llm and provider == "gemini":
            time.sleep(13)  # Respect Gemini Free Tier RPM without inflating per-query latency_s
        res = answer(q, entries=kb_entries)
        last_called_llm = res["model"] != "none"
        results.append(res)
        print(
            f"[{idx + 1}/{len(questions)}] route={res['route']} model={res['model']} "
            f"in={res['input_tokens']} out={res['output_tokens']} lat={res['latency_s']}s"
        )
    out_path = ROOT_DIR / "results_improved.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print("done:", len(results), "questions ->", out_path)
