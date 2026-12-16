# Daily Brew – AI Support Assistant (Part B) & Order Tracking Tool (Part C)

Internal engineering assignment for **Daily Brew** (a D2C coffee brand selling cold brew, coffee beans, and instant coffee):
- **Part B (`part_b/`, `kb/`, `eval/`)**: Reducing **Brew Buddy** AI assistant API costs without degrading answer quality.
- **Part C (`part_c/`)**: Django + Bootstrap + SQLite internal **"Where is my order?"** tool for customer support.

---

## Project Structure

```text
├── .env / .env.example          # Environment config (.env is gitignored; add your API key in .env)
├── requirements.txt             # Python dependencies
├── AGENTS.md                    # Instructions & rules for AI coding tools
├── AI_NOTES.md                  # Real bugs/sub-optimal AI outputs caught + design decision
├── ai-logs/                     # AI coding session logs
├── kb/                          # 18 knowledge base entries (kb-001.txt .. kb-018.txt)
├── eval/
│   ├── questions.txt            # 15 evaluation questions (medical, off-topic, angry, Hinglish, unanswerable)
│   └── expected.md              # 1-line expected answer criteria for each question
├── part_b/
│   ├── llm_client.py            # Provider wrapper (Gemini / Groq / OpenAI) returning exact token counts
│   ├── baseline.py              # Naive baseline (sends entire KB to large model every time)
│   ├── improved.py              # Cost-optimized pipeline (BM25 retrieval + skip LLM + routing + cache)
│   ├── evaluate.py              # Computes avg tokens, latency, and INR cost/1,000 queries from JSON results
│   ├── test_part_b.py           # Offline unit verification for retrieval, routing, skip, and caching
│   └── dubai_config.json        # Bonus: multi-market config example for Dubai (AED, EN/AR)
└── part_c/
    ├── manage.py
    ├── data/
    │   ├── generate_data.py     # Grows sample data to 1,000 orders and 26 tickets
    │   ├── orders.csv           # 1,000 order records (DB10231..DB11230)
    │   └── tickets.csv          # 26 support tickets (T501..T526)
    ├── support_portal/          # Django project settings & URLs
    └── tracker/                 # Models, indexed search, suggested replies, flags, Bootstrap UI, tests
```

---

## Quick Start (< 5 Minutes)

### 1. Activate the Virtual Environment & Install Dependencies
On Windows PowerShell:
```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
*(If creating a fresh venv: `python -m venv .venv` first.)*

### 2. Configure Environment Variables (`.env`)
A `.env` file is already created from `.env.example`. Open `.env` and paste your API key for your chosen provider (`gemini`, `groq`, or `openai`):

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_key_here
LARGE_MODEL=gemini-3.5-flash
SMALL_MODEL=gemini-3.5-flash-lite
USD_TO_INR=85.0
```

| Variable | Purpose |
|---|---|
| `LLM_PROVIDER` | `gemini`, `groq`, or `openai` |
| `GEMINI_API_KEY` / `GROQ_API_KEY` / `OPENAI_API_KEY` | API key for the selected provider |
| `LARGE_MODEL` / `SMALL_MODEL` | Models used by baseline (`LARGE_MODEL`) and improved router |
| `USD_TO_INR` | Exchange rate used to compute cost per 1,000 questions in ₹ |
| `DJANGO_SECRET_KEY` / `DJANGO_DEBUG` | Django settings for Part C |

### 3. Run Part B (Brew Buddy Evaluation)
```powershell
# Optional offline retrieval & routing sanity check (no API key needed)
python part_b/test_part_b.py

# Run baseline and improved on the 15 questions (requires API key in .env)
python part_b/baseline.py
python part_b/improved.py

# Print comparison metrics and INR cost table
python part_b/evaluate.py
```

### 4. Run Part C (Order Tracking & Support Web App)
```powershell
cd part_c
python manage.py migrate
python manage.py load_csv_data
python manage.py runserver
```
Open **http://127.0.0.1:8000/** in your browser.

To run Part C automated tests:
```powershell
cd part_c
python manage.py test
```

---

## Part B: Brew Buddy Cost & Quality Optimization

### Approach Used (`part_b/improved.py`)
1. **Retrieval (BM25 + Stopword Filtering + Hinglish Synonyms):** Instead of sending all 18 KB files (~1,000+ prompt tokens) on every query, `retrieve_top_kb()` selects only the top 3 matching KB entries using `BM25Okapi`. Common Hinglish terms (`kitne`, `din`, `chalega`, `kaise`, `banate`) are mapped to English equivalents so queries like *"cold brew kitne din chalega?"* accurately retrieve `kb-001` and `kb-008`. Off-topic queries with zero keyword overlap receive `"No matching knowledge base entries found."` rather than irrelevant context.
2. **Skip the LLM for Order-Status Queries:** `is_order_status_query()` detects pure order-tracking queries (e.g., *"My order hasn't arrived yet. Can you check where it is?"*) while excluding policy/damage questions, and returns the deterministic handover response from `kb-004` with **0 LLM tokens**.
3. **Model Routing (`SMALL_MODEL` vs. `LARGE_MODEL`):** Straightforward KB lookups route to `SMALL_MODEL` (`gemini-2.5-flash-lite`), while sensitive/complex queries (pregnancy, heart conditions, blood pressure medication, angry refund demands, leaking bottles, multi-part Hinglish) escalate to `LARGE_MODEL` (`gemini-2.5-flash`).
4. **Normalized Response Cache:** Repeated or punctuation-variant questions hit an in-memory normalized cache in 0 tokens.

### Cost Calculation Formula
```text
Cost per query (₹) = (
    (input_tokens  / 1,000,000) * input_price_usd_per_1M
  + (output_tokens / 1,000,000) * output_price_usd_per_1M
) * USD_TO_INR

Est. cost per 1,000 questions (₹) = (Total cost across 15 questions / 15) * 1,000
```

Published model pricing configured in `part_b/evaluate.py` (USD per 1M tokens, input / output):
- `gemini-3.5-flash`: \$1.50 / \$9.00
- `gemini-3.7-flash` (fallback when `gemini-3.5-flash` hit its 20/day Free Tier quota): \$0.75 / \$3.75 (introductory pricing)
- `gemini-3.5-flash-lite`: \$0.30 / \$2.50
- `llama-3.3-70b-versatile` (Groq): \$0.59 / \$0.79
- `llama-3.1-8b-instant` (Groq): \$0.05 / \$0.08

### Baseline vs. Improved Comparison Table (Measured Results)
Measured across all 15 questions in `eval/questions.txt` (`results_baseline.json` vs. `results_improved.json`, `USD_TO_INR=85.0`) and manually scored against `eval/expected.md`:

| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (₹) | Avg latency (s) | Good answers (out of 15) |
|---|---:|---:|---:|---:|---:|
| Baseline (`gemini-3.5-flash`) | 1145.5 | 423.7 | ₹470.15 | 2.88 | 15 / 15 |
| Improved (`Mine`) | 221.6 | 176.5 | ₹63.11 | 11.30 | 15 / 15 |

**Key Takeaways from Actual Measurement:**
- **80.7% fewer input tokens** (`1145.5` → `221.6`) via BM25 top-3 retrieval (`0` tokens for off-topic/order-status skip).
- **86.6% lower cost** (`₹470.15` → `₹63.11` per 1,000 questions) while maintaining **15/15** answer quality.
- **Latency nuance:** The 10 queries handled by `gemini-3.5-flash-lite` (9 queries) and deterministic order-status skip (1 query) averaged **1.16 s** (faster than baseline's `2.88 s`). The overall improved average (`11.30 s`) was pulled up by the 5 escalated queries routed to `gemini-3.7-flash` (fallback after `gemini-3.5-flash` hit its 20 RPD Free Tier quota), which generated `328–731` reasoning/output tokens and encountered transient `503` SDK retries during Q12 (`61.63 s`).

### Optional Bonus: Supporting Dubai Launch Without Copy-Pasting
Instead of duplicating `baseline.py`, `improved.py`, or prompt code for Dubai, externalize market-specific metadata into a configuration file like [`part_b/dubai_config.json`](file:///c:/Users/Lenovo/Desktop/gutbasket/part_b/dubai_config.json) keyed by `country_code` (`IN` vs. `AE_DUBAI`):
- `kb_dir`: points to `kb/in` or `kb/dubai` (which holds AED prices and 1–2 day Dubai delivery SLAs, while shared brewing/caffeine/health-safety KB files can be symlinked or merged from `kb/shared`).
- `currency`, `delivery_sla_days`, and `reply_language_instruction` (`"Respond in the same language as the customer (English or Arabic)."`): injected dynamically into the system prompt at runtime based on the storefront/region parameter.

---

## Part C: Internal Order Tracking & Support Tool

Built with **Python, Django 5, SQLite, HTML/CSS, JavaScript, and Bootstrap 5**.

### Features Implemented
1. **Realistic Dataset (`part_c/data/generate_data.py`):** Starts with the 4 required sample orders (`DB10231`–`DB10234`) and 2 sample tickets (`T501`–`T502`) and generates **1,000 orders** and **26 tickets**.
2. **Customer-Centric Search:** Search by **Customer Phone**, **Order ID**, or **AWB** (`?q=...`). Identifies the customer and displays **all orders belonging to that customer, sorted newest first** (`-created_at`), highlighting the exact matched row.
3. **Editable Suggested Replies:** For each open ticket, fetches the customer's **latest order**, generates a tailored draft reply based on its status (`packed`, `shipped`, `delivered`, `returned`), and lets the support agent edit the text before clicking **Send Reply & Mark Resolved** (saved in SQLite via AJAX/POST).
4. **Priority Flags:**
   - **Flag 1 (Delayed Orders):** Highlights orders with `status = "shipped"` created more than 7 days ago and still not delivered (`143` orders in the generated dataset).
   - **Flag 2 (Multiple Open Tickets):** Highlights customers with `> 1` open support ticket (`4` customers in the generated dataset, including `9876500011`).

### Performance at 1 Lakh (100,000) Orders
- **Would search still be fast?** Scanning a raw 100,000-row CSV linearly on every request ($O(N)$ disk read + string parsing) would degrade as traffic grows. With **SQLite + B-tree indexes** (`part_c/tracker/models.py`), searching 100,000 orders takes **sub-millisecond ($O(\log N)$)** time (~17 tree comparisons instead of 100,000 row scans).
- **Indexes used (`Order` model):**
  - `order_id` (`primary_key=True` → unique B-tree index)
  - `customer_phone` (`db_index=True` + composite B-tree index `(customer_phone, -created_at)` so fetching all orders of a customer newest-first is an indexed range scan with zero in-memory sorting)
  - `awb` (`db_index=True` → fast courier tracking lookup)
  - `(status, created_at)` composite index for the `shipped` > 7 days delayed-order flag query.

---

## What I Would Do Next With Another Week
1. **LLM-as-a-Judge Automated Eval:** Add a script scoring Part B outputs automatically against `eval/expected.md` alongside human review, and add semantic embedding fallback for unseen Hinglish phrasing.
2. **Live Courier Webhook Sync (Part C):** Replace static `orders.csv` timestamps with a real `shipped_at` timestamp and periodic Delhivery/BlueDart status polling so delay flags reflect transit time rather than order creation time.
3. **Persistent Cache & Rate Limiting:** Move Part B's in-memory cache to Redis/SQLite with semantic similarity matching and add response streaming to the support UI.
