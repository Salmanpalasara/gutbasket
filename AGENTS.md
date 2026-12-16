# AGENTS.md – Instructions for AI Coding Tools

## Project Overview
Daily Brew is a D2C coffee brand assignment with two parts:
- **Part B (`part_b/`, `kb/`, `eval/`)**: Cost-efficient optimization of the "Brew Buddy" AI customer support assistant (baseline vs. improved).
- **Part C (`part_c/`)**: Internal "Where is my order?" customer support tool built with Python, Django, SQLite, HTML, CSS, JavaScript, and Bootstrap 5.

*(Part A is intentionally excluded per assignment scope.)*

## Repository Structure
```
├── .env / .env.example      # API keys & configuration (.env is gitignored)
├── requirements.txt         # Python dependencies
├── kb/                      # Knowledge base entries (kb-001.txt .. kb-018.txt)
├── eval/                    # 15-question evaluation set (questions.txt, expected.md)
├── part_b/                  # Brew Buddy baseline.py, improved.py, llm_client.py, evaluate.py
├── part_c/                  # Django order tracking & ticket reply dashboard + CSV data
├── ai-logs/                 # Exported AI session logs
├── AI_NOTES.md              # Real bugs/sub-optimal AI outputs caught + design overrides
└── README.md                # Setup, metrics, cost math, scaling explanation
```

## Development Instructions
1. Always activate the virtual environment: `.\.venv\Scripts\Activate.ps1` (Windows) or `source .venv/bin/activate` (macOS/Linux).
2. Install dependencies: `pip install -r requirements.txt`.
3. Never hardcode API keys; always load from `.env` via `python-dotenv`.
4. Preserve `part_b/baseline.py` matching the original starter structure so comparisons remain fair.

## Coding Conventions
- Keep functions small, single-purpose, and readable for live code walkthroughs.
- Use `pathlib.Path` for cross-platform paths.
- Use Django ORM with explicit `db_index=True` on search fields (`customer_phone`, `awb`, `status`, `created_at`).
- Keep UI clean and responsive using Bootstrap 5 CDN + vanilla JS.

## How to Run
- **Part B Baseline**: `python part_b/baseline.py`
- **Part B Improved**: `python part_b/improved.py`
- **Part B Metrics Table**: `python part_b/evaluate.py`
- **Part C Server**:
  ```bash
  cd part_c
  python manage.py migrate
  python manage.py load_csv_data
  python manage.py runserver
  ```

## Do / Do Not Rules for AI Tools
- **DO** use the exact starter code structure for `part_b/baseline.py`.
- **DO** verify every command and test output directly before reporting it.
- **DO NOT** invent, estimate, or fabricate token counts, latencies, or evaluation scores.
- **DO NOT** implement Part A or add features outside the Part B & Part C requirements.
- **DO NOT** commit `.env` or real API keys.
