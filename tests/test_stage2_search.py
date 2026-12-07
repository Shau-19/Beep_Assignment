"""Stage 2: search(jobs, city=None, role_contains=None, fresher_only=True)."""
import copy
import pytest
from jobfeed.feed import load, search, fresher_feed, is_fresher, normalize_city, dedupe, CITY_ALIASES

JOBS = load()
CITIES = sorted({normalize_city(j["city"]) for j in JOBS})


def posted(jobs):
    return [j["posted_on"] for j in jobs]


def test_defaults_equal_the_fresher_feed_newest_first():
    out = search(JOBS)
    assert sorted(map(str, out)) == sorted(map(str, fresher_feed(JOBS)))
    assert posted(out) == sorted(posted(out), reverse=True)

@pytest.mark.parametrize("city", CITIES)
def test_city_filter_on_real_data(city):
    out = search(JOBS, city=city)
    assert out and all(j["city"] == city for j in out)
    assert posted(out) == sorted(posted(out), reverse=True)

@pytest.mark.parametrize("alias,canonical", CITY_ALIASES.items())
def test_city_filter_accepts_aliases_and_any_case(alias, canonical):
    expected = search(JOBS, city=canonical)
    assert search(JOBS, city=alias) == expected
    assert search(JOBS, city=alias.upper()) == expected

def test_q_is_case_insensitive_substring_of_title():
    out = search(JOBS, role_contains="ANALYST")
    assert out and all("analyst" in j["title"].lower() for j in out)
    assert out == search(JOBS, role_contains="analyst")

def test_q_ignores_extra_spaces():
    assert search(JOBS, role_contains="  data   analyst ") == search(JOBS, role_contains="data analyst")

def test_city_and_q_combine_as_and():
    out = search(JOBS, city="Pune", role_contains="analyst")
    assert out == [j for j in search(JOBS, city="Pune") if "analyst" in j["title"].lower()]

@pytest.mark.parametrize("blank", [None, "", "   "])
def test_blank_filters_mean_no_filter(blank):
    assert search(JOBS, city=blank, role_contains=blank) == search(JOBS)

def test_no_match_returns_empty_list():
    assert search(JOBS, city="Atlantis") == []
    assert search(JOBS, role_contains="astronaut") == []

def test_fresher_only_false_includes_experienced_posts_but_still_dedupes():
    everyone = search(JOBS, fresher_only=False)
    assert len(everyone) == len(dedupe(JOBS))
    assert any(not is_fresher(j) for j in everyone)
    assert all(is_fresher(j) for j in search(JOBS, fresher_only=True))

def test_does_not_mutate_input():
    before = copy.deepcopy(JOBS)
    search(JOBS, city="bangalore", role_contains="dev", fresher_only=False)
    assert JOBS == before

def test_results_are_copies():
    out = search(JOBS)
    out[0]["title"] = "changed"
    assert all(j["title"] != "changed" for j in JOBS)

def test_same_date_keeps_input_order_and_bad_dates_go_last():
    jobs = [{"id": i, "experience": "Fresher", "city": "Pune", "title": "X", "url": f"https://x/{i}", "posted_on": d}
            for i, d in enumerate(["2026-11-01", None, "2026-11-05", "not-a-date", "2026-11-05"])]
    assert [j["id"] for j in search(jobs)] == [2, 4, 0, 1, 3]

def test_empty_input():
    assert search([]) == []
