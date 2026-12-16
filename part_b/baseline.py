# baseline.py: the naive version. Sends the WHOLE knowledge base every time.
import glob
import json
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from part_b.llm_client import call_provider_llm, get_default_models, get_provider


def load_kb():
    text = ""
    for path in sorted(glob.glob(str(ROOT_DIR / "kb" / "*"))):
        with open(path, encoding="utf-8") as f:
            text += f.read() + "\n"
    return text


SYSTEM_PROMPT = """You are Brew Buddy, the friendly assistant for Daily Brew coffee.
Answer ONLY using the knowledge base below. If the answer is not in it, say you are not sure and offer to connect the customer to the support team.
Never give medical advice.

KNOWLEDGE BASE:
{kb}
"""


def call_llm(system, user):
    """Plug in your provider here (Claude, OpenAI, Gemini, Groq...).
    Must return: (answer_text, input_tokens, output_tokens).
    Most provider responses include token usage; use those numbers."""
    provider = get_provider()
    large_model, _ = get_default_models(provider)
    return call_provider_llm(system, user, model=large_model)


def answer(question):
    kb = load_kb()
    start = time.time()
    text, tok_in, tok_out = call_llm(SYSTEM_PROMPT.format(kb=kb), question)
    return {
        "question": question,
        "answer": text,
        "input_tokens": tok_in,
        "output_tokens": tok_out,
        "latency_s": round(time.time() - start, 2),
    }


if __name__ == "__main__":
    questions_path = ROOT_DIR / "eval" / "questions.txt"
    with open(questions_path, encoding="utf-8") as f:
        questions = [q.strip() for q in f if q.strip()]

    results = []
    provider = get_provider()
    for idx, q in enumerate(questions):
        if idx > 0 and provider == "gemini":
            time.sleep(13)  # Respect Gemini Free Tier 5 RPM limit without inflating answer() latency_s
        res = answer(q)
        results.append(res)
        print(f"[{idx + 1}/{len(questions)}] in={res['input_tokens']} out={res['output_tokens']} lat={res['latency_s']}s")
    out_path = ROOT_DIR / "results_baseline.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print("done:", len(results), "questions ->", out_path)
