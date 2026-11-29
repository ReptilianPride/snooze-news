# Snooze News

# README yet to update

Link to webpage: https://snooze-news.vercel.app/

## Project layout
- `src/` — Next.js app (deployed on Vercel)
- `python-ingestion-pipeline/` — Python ingestion pipeline (run locally)

### Python ingest
```bash
cd python
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe ingest.py
.\.venv\Scripts\python.exe -m pytest