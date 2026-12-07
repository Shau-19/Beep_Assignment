"""Stage 1: cleaning rules (city, experience, dedupe, fresher feed).
Unit tests pin each rule; data tests check invariants on the real 325 posts, not magic counts."""
import copy
import pytest
from jobfeed.feed import (CITY_ALIASES, FRESHER_MAX_YEARS, load, normalize_city, min_years,
                          is_fresher, dedupe, fresher_feed, _clean_url)

JOBS = load()


# --------------------------------------------------------------------------- normalize_city
@pytest.mark.parametrize("alias,canonical", CITY_ALIASES.items())
@pytest.mark.parametrize("variant", [str.lower, str.upper, str.title, lambda s: f"  {s}  "])
def test_every_alias_matches_in_any_case_and_spacing(alias, canonical, variant):
    assert normalize_city(variant(alias)) == canonical

@pytest.mark.parametrize("raw,expected", [("PUNE", "Pune"), ("hyderabad", "Hyderabad"),
                                          ("new   delhi", "New Delhi"), ("Remote", "Remote")])
def test_unknown_cities_are_tidied(raw, expected):
    assert normalize_city(raw) == expected

@pytest.mark.parametrize("bad", [None, "", "   "])
def test_empty_city_does_not_crash(bad):
    assert normalize_city(bad) == ""

def test_normalize_city_is_idempotent_on_real_data():
    for j in JOBS:
        once = normalize_city(j["city"])
        assert normalize_city(once) == once


# --------------------------------------------------------------------------- min_years
@pytest.mark.parametrize("text,expected", [
    # every format found in data/jobs.json
    ("Fresher", 0), ("Freshers welcome", 0), ("Internship", 0), ("0-1 years", 0), ("0 to 1 year", 0),
    ("0-2 yrs", 0), ("1-3 years", 1), ("2+ years", 2), ("3-5 years", 3), ("5+ years", 5),
    # general rules beyond the data
    ("3 - 1 years", 1),                 # lowest number, whatever the order
    ("Entry-level", 0), ("entry level", 0), ("no experience required", 0),
    ("up to 2 years", 0), ("< 2 years", 0), ("max 3 yrs", 0),
    ("1 to max 3 years", 1),            # upper-bound word only matters for a single number
    ("6 months", 0.5), ("0-6 months", 0), ("18 months", 1.5),
    ("1.5-3 years", 1.5),
    ("International sales, 3+ years", 3),   # 'intern' must match a whole word only
])
def test_min_years_rules(text, expected):
    assert min_years(text) == expected

@pytest.mark.parametrize("bad", [None, "", "   ", "Not specified", "competitive"])
def test_min_years_unparseable_is_none(bad):
    assert min_years(bad) is None

def test_every_experience_in_data_is_understood():
    """Guardrail: a new wording in the data must not silently drop out of the feed."""
    unknown = {j["experience"] for j in JOBS if min_years(j["experience"]) is None}
    assert not unknown, f"add a rule for: {unknown}"


# --------------------------------------------------------------------------- is_fresher
@pytest.mark.parametrize("exp,expected", [("Fresher", True), ("0-2 yrs", True), ("1-3 years", True),
                                          ("18 months", False), ("2+ years", False), ("5+ years", False)])
def test_is_fresher_boundary(exp, expected):
    assert is_fresher({"experience": exp}) is expected

@pytest.mark.parametrize("job", [{}, {"experience": None}, {"experience": "TBD"}])
def test_is_fresher_is_false_for_missing_or_unknown_experience(job):
    assert is_fresher(job) is False


# --------------------------------------------------------------------------- dedupe
def job(url="https://x/1", **kw):
    return {"company": "Acme Labs", "title": "Data Analyst", "city": "Pune", "url": url, **kw}

@pytest.mark.parametrize("copy_url", ["https://x/1?utm_source=feed", "https://x/1?utm_medium=a&utm_campaign=b",
                                      "https://X/1/", "https://x/1#apply", "https://x/1?gclid=123"])
def test_tracking_noise_in_url_is_the_same_post(copy_url):
    assert len(dedupe([job(), job(copy_url)])) == 1

def test_real_query_params_still_make_different_posts():
    assert len(dedupe([job("https://x/apply?id=1"), job("https://x/apply?id=2")])) == 2

def test_param_order_does_not_matter():
    assert len(dedupe([job("https://x/a?id=1&lang=en"), job("https://x/a?lang=en&id=1&utm_x=1")])) == 1

def test_different_posts_sharing_company_title_city_are_kept():
    assert len(dedupe([job("https://x/1"), job("https://x/2")])) == 2

def test_without_url_falls_back_to_company_title_city_ignoring_case():
    a = job(url=None)
    b = {"company": "ACME LABS", "title": "data analyst", "city": "pune", "url": ""}
    assert len(dedupe([a, b])) == 1

def test_dedupe_keeps_first_copy_and_order():
    a, b, c = job("https://x/1", id=1), job("https://x/2", id=2), job("https://x/1?utm_source=y", id=3)
    assert [j["id"] for j in dedupe([a, b, c])] == [1, 2]

def test_dedupe_on_real_data_leaves_unique_urls():
    out = dedupe(JOBS)
    assert len({_clean_url(j["url"]) for j in out}) == len(out)


# --------------------------------------------------------------------------- fresher_feed
def test_senior_copy_cannot_knock_out_fresher_post():
    senior = job("https://x/1", experience="3-5 years")
    fresher = job("https://x/1?utm_source=feed", experience="Fresher")
    assert fresher_feed([senior, fresher]) == [dict(fresher, city="Pune")]

def test_feed_does_not_mutate_input():
    before = copy.deepcopy(JOBS)
    fresher_feed(JOBS)
    assert JOBS == before

def test_feed_skips_non_dict_records():
    assert fresher_feed([None, "junk", 42, job(experience="Fresher")]) == [job(experience="Fresher")]

def test_feed_on_real_data_invariants():
    feed = fresher_feed(JOBS)
    assert feed, "feed should not be empty"
    assert all(is_fresher(j) for j in feed)
    assert all(j["city"] == normalize_city(j["city"]) for j in feed)            # cities canonical
    assert len({_clean_url(j["url"]) for j in feed}) == len(feed)               # no duplicates
    kept = {_clean_url(j["url"]) for j in feed}
    lost = [j["id"] for j in JOBS if is_fresher(j) and _clean_url(j["url"]) not in kept]
    assert not lost, f"fresher posts missing from feed: {lost}"                 # the ISSUE.md bug

def test_fresher_threshold_rule_is_one_year():
    assert FRESHER_MAX_YEARS == 1
