# AI Notes – Observations, Fixes, and Design Decisions

This document records actual issues observed during development and verification of the Daily Brew project, how each was caught and resolved, and one architectural decision made deliberately.

---

## 1. Three Issues Caught & Fixed During Development

### Issue 1: Order-Status Short-Circuit Catching Policy & Damage Questions
- **What went wrong:** The initial pattern idea for skipping the LLM on order-related messages risked matching general shipping questions (e.g., *"How many days does delivery normally take?"*) or damaged-bottle complaints (*"One of the bottles in my box is leaking"*), which would wrongly return the generic "share your order number" handover instead of answering the 3–7 day SLA or 48-hour photo refund policy.
- **How it was caught & fixed:** While checking all 15 questions in `eval/questions.txt` against `part_b/test_part_b.py`, we added explicit guard exclusions (`"normally take"`, `"how many days"`, `"leaking"`, `"damaged"`, `"cancel"`) in `is_order_status_query()` inside `part_b/improved.py`. Verified that Question 7 skips the LLM (`SKIP_LLM`, 0 tokens) while Questions 6 and 8 still route to the LLM with the right KB entries.

### Issue 2: BM25 Retrieval Missing Hinglish Queries & Matching Stopwords on Off-Topic Questions
- **What went wrong:** Pure English BM25 over `kb/*.txt` fails on Hinglish queries like *"cold brew kitne din chalega?"* (words like `kitne`, `din`, `chalega` do not exist in the English KB) and can produce spurious non-zero scores on off-topic/unanswerable questions (*"Who won the IPL?"*, *"Do you have a physical cafe in Indiranagar?"*) via common words like `who`, `the`, `in`, `do`, `you`, `have`.
- **How it was caught & fixed:** In `part_b/improved.py`, we added `STOPWORDS` filtering and a lightweight `HINGLISH_SYNONYMS` map (`din` → `days shelf life`, `chalega` → `last finish storage`, `kaise`/`banate` → `prepare brew`, etc.). Verified via `part_b/test_part_b.py`: Question 13 (`cold brew kitne din chalega?`) now scores `12.12` and retrieves `kb-001` first, Question 14 retrieves both `kb-006` and `kb-018`, and Questions 11 & 15 score `0.00` (`kb=[]`) so irrelevant KB entries are not stuffed into the prompt.

### Issue 3: Naive vs. Timezone-Aware Datetime Handling & Background Dependency Timing
- **What went wrong:**
  1. CSV timestamps in `part_c/data/orders.csv` (e.g., `2026-11-20T10:12:00`) are timezone-naive ISO strings, whereas Django's `USE_TZ = True` uses timezone-aware datetimes (`timezone.now()`). Comparing them directly in `is_order_delayed()` would fail or emit runtime warnings.
  2. During environment setup, running an import verification check while `pip install -r requirements.txt` was still running in the background failed with `ModuleNotFoundError: No module named 'google'`.
- **How it was caught & fixed:** In `part_c/tracker/management/commands/load_csv_data.py`, every parsed `created_at` string is explicitly converted with `timezone.make_aware(..., tz)` using `Asia/Kolkata`. We also waited for the `pip` task to complete and re-verified all imports, migrations, data loading (`1,000` orders, `26` tickets), and Django unit tests (`4/4` passing).

### Issue 4 (Live API Integration): Deprecated Default Model & Retry-Loop `UnboundLocalError`
- **What went wrong:**
  1. Initial `.env.example` / `llm_client.py` defaults used `gemini-2.5-flash` and `gemini-2.5-flash-lite`, which returned `404 NOT_FOUND` on new Gemini API keys (*"no longer available to new users"*).
  2. When adding a 429 retry loop in `part_b/llm_client.py`, the final retry iteration (`attempt == 3`) hit `continue` instead of re-raising, causing `UnboundLocalError: cannot access local variable 'response'` once `gemini-3.5-flash` exhausted its 20 requests/day Free Tier quota.
- **How it was caught & fixed:** Caught both errors during live execution of `baseline.py` and `improved.py`. Listed supported models via `client.models.list()`, updated defaults/mapping to `gemini-3.5-flash` / `gemini-3.5-flash-lite`, fixed the retry guard (`and attempt < 3`), added fast detection of `GenerateRequestsPerDay` (`DailyQuotaExhaustedError`) + fallback to `gemini-3.7-flash` on escalated queries, and re-ran both evaluations cleanly (15/15 answers saved in `results_baseline.json` and `results_improved.json`).

---

## 2. One Decision Made Against the Simpler Default Suggestion

- **Decision:** Built Part C as a **Django + SQLite web portal with Bootstrap 5 and explicit B-tree database indexes** instead of a simple CSV-scanning script or CLI tool.
- **Why:** Scanning `orders.csv` linearly on every lookup is $O(N)$ and does not persist edited/sent support ticket replies. Using SQLite through Django ORM with `db_index=True` on `customer_phone`, `awb`, `status`, `created_at`, plus a composite index on `(customer_phone, -created_at)`, makes lookups $O(\log N)$ even at 1,00,000+ orders and gives the support team a clean Bootstrap UI to search orders, see delayed/multi-ticket flags, and edit suggested replies before resolving tickets.
