"""Stage 3: GET /jobs over HTTP. The API must return exactly what search() returns."""
import pytest
pytest.importorskip("fastapi")   # API tests skip (not crash) where only the core deps are installed
pytest.importorskip("httpx")
from fastapi.testclient import TestClient
from jobfeed.api import app, MAX_PARAM_LENGTH
from jobfeed.feed import load, search

client = TestClient(app)
JOBS = load()


@pytest.mark.parametrize("params,kwargs", [
    ({}, {}),
    ({"city": "Pune", "q": "analyst"}, {"city": "Pune", "role_contains": "analyst"}),
    ({"city": "bangalore"}, {"city": "bangalore"}),
    ({"q": "INTERN"}, {"role_contains": "INTERN"}),
    ({"fresher_only": "false"}, {"fresher_only": False}),
    ({"city": "Atlantis"}, {"city": "Atlantis"}),
])
def test_jobs_matches_search(params, kwargs):
    r = client.get("/jobs", params=params)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/json")
    assert r.json() == search(JOBS, **kwargs)

def test_example_from_the_brief_is_newest_first():
    out = client.get("/jobs?city=Pune&q=analyst").json()
    assert out and all(j["city"] == "Pune" and "analyst" in j["title"].lower() for j in out)
    dates = [j["posted_on"] for j in out]
    assert dates == sorted(dates, reverse=True)

@pytest.mark.parametrize("value,expected", [("true", True), ("1", True), ("false", False), ("0", False)])
def test_fresher_only_accepts_common_booleans(value, expected):
    assert client.get("/jobs", params={"fresher_only": value}).json() == search(JOBS, fresher_only=expected)

def test_bad_boolean_is_rejected():
    assert client.get("/jobs", params={"fresher_only": "maybe"}).status_code == 422

@pytest.mark.parametrize("param", ["city", "q"])
def test_overlong_params_are_rejected(param):
    assert client.get("/jobs", params={param: "x" * (MAX_PARAM_LENGTH + 1)}).status_code == 422

def test_unknown_params_are_ignored():
    assert client.get("/jobs", params={"page": "2"}).json() == search(JOBS)

def test_health_and_index():
    assert client.get("/health").json() == {"status": "ok", "jobs_loaded": len(JOBS)}
    assert "/jobs" in client.get("/").json()["endpoints"]

def test_only_get_is_allowed():
    assert client.post("/jobs").status_code == 405
