# AI Session Logs

## Summary of Session Steps & Verification
1. Created Python 3.11 virtual environment (`.venv`) and installed `django`, `python-dotenv`, `openai`, `google-genai`, and `rank-bm25`.
2. Created `.env` (gitignored, ready for user API key) and `.env.example`.
3. Created 18 knowledge base entries in `kb/kb-001.txt` .. `kb/kb-018.txt` (including exact required `kb-001` to `kb-005` plus 13 entries covering brewing, storage, caffeine, products, offers, and orders).
4. Created the 15-question evaluation set (`eval/questions.txt`) and grading rubric (`eval/expected.md`).
5. Implemented Part B (`part_b/baseline.py` preserving starter structure, `part_b/llm_client.py`, `part_b/improved.py` with BM25 retrieval + Hinglish expansion + order-status skip + model routing + normalized cache, `part_b/evaluate.py`, and `part_b/dubai_config.json`).
6. Verified Part B offline logic via `.venv\Scripts\python.exe part_b\test_part_b.py` (all checks passed).
7. Generated `part_c/data/orders.csv` (1,000 rows starting from `DB10231`–`DB10234`) and `part_c/data/tickets.csv` (26 rows starting from `T501`–`T502`) via `part_c/data/generate_data.py`.
8. Built the Django + Bootstrap 5 Part C support portal (`part_c/support_portal/`, `part_c/tracker/`), migrated SQLite, loaded all 1,000 orders and 26 tickets, and verified 4/4 Django tests (`manage.py test`) and live DB flag counts (`143` delayed orders, `4` multi-ticket customers).

> **Tip for submission:** If you also want the raw IDE/agent conversation transcript file in this folder, export/copy your session transcript into `ai-logs/` before pushing to GitHub.
