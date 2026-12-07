"""HTTP layer over search(). Run locally:  uvicorn jobfeed.api:app --reload
GET /jobs?city=Pune&q=analyst[&fresher_only=false]  -> JSON list, newest first."""
from functools import lru_cache
from typing import Optional
from fastapi import FastAPI, Query
from .feed import load, search

MAX_PARAM_LENGTH = 100  # guardrail: reject absurdly long query strings with 422

app = FastAPI(title="Fresher job feed", version="1.0.0")


@lru_cache(maxsize=1)
def jobs():
    """Read data/jobs.json once per process."""
    return load()


@app.get("/")
def index():
    return {"endpoints": {"/jobs": "?city=Pune&q=analyst&fresher_only=true", "/health": "status", "/docs": "API docs"}}


@app.get("/health")
def health():
    return {"status": "ok", "jobs_loaded": len(jobs())}


@app.get("/jobs")
def get_jobs(
    city: Optional[str] = Query(None, max_length=MAX_PARAM_LENGTH, description="City; aliases like Bangalore work"),
    q: Optional[str] = Query(None, max_length=MAX_PARAM_LENGTH, description="Text to find in the job title"),
    fresher_only: bool = Query(True, description="Only posts that accept 0-1 years"),
):
    return search(jobs(), city=city, role_contains=q, fresher_only=fresher_only)
