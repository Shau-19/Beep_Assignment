# job-feed-starter (practice repo for a hiring task)

A small Python job feed. `jobfeed/feed.py` cleans `data/jobs.json` (325 fictional posts) into a fresher-only feed,
and `jobfeed/api.py` serves `search()` over HTTP.

```
pip install -r requirements-dev.txt
pytest -q                                   # 3 original tests + 3 staged suites
uvicorn jobfeed.api:app --reload            # http://127.0.0.1:8000/jobs?city=Pune&q=analyst
```

| Stage | Code | Tests |
|---|---|---|
| 1. Cleaning (city, experience, dedupe, fresher feed) | `jobfeed/feed.py` | `tests/test_feed.py`, `tests/test_stage1_cleaning.py` |
| 2. `search(jobs, city, role_contains, fresher_only)` | `jobfeed/feed.py` | `tests/test_stage2_search.py` |
| 3. `GET /jobs?city=&q=&fresher_only=` | `jobfeed/api.py` | `tests/test_stage3_api.py` |

**Deploy (Render, free):** New → Blueprint → pick this repo; `render.yaml` sets build/start commands and `/health` check.

Business rules (city aliases, fresher threshold, experience wording, tracking params) live in the RULES block at the top of `feed.py`.
See `ISSUE.md` for the task and `NOTES.md` for what changed.
