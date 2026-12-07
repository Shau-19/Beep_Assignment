"""Tiny job feed for freshers. Read data/jobs.json, clean it, and filter it.

Pipeline:  load -> is_fresher -> dedupe -> normalize_city -> search (filter + sort)
All business rules live in the RULES block below; the functions only apply them,
so a new city alias, tracking param or experience wording is a one-line rule change.
"""
import json, os, re
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

# ----------------------------------------------------------------------------- RULES
# Spellings that mean the same city -> canonical name. Keys are lowercase; anything
# not listed is just tidied (extra spaces removed, Title Case).
CITY_ALIASES = {"bangalore": "Bengaluru", "gurgaon": "Gurugram", "delhi": "New Delhi", "navi mumbai": "Mumbai"}

# A post is for freshers if the smallest experience it accepts is <= this many years.
FRESHER_MAX_YEARS = 1

# Words that mean "no experience needed" (matched as whole words, plural allowed).
ZERO_EXPERIENCE_WORDS = ("fresher", "intern", "internship", "entry level", "entry-level", "no experience")

# Wording that makes a single number an upper bound ("up to 2 years"), so the minimum is 0.
UPPER_BOUND_WORDS = ("up to", "upto", "max", "maximum", "under", "less than", "below", "within")

# Query params that only track where a click came from; they don't change which post it is.
TRACKING_PARAM_PREFIXES = ("utm_",)
TRACKING_PARAMS = ("gclid", "fbclid", "msclkid", "mc_cid", "mc_eid", "ref")

DEFAULT_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "jobs.json")
# -------------------------------------------------------------------------------------

def _words_regex(words):
    return re.compile(r"\b(?:%s)s?\b" % "|".join(re.escape(w).replace(r"\ ", r"\s+") for w in words))

_ZERO_EXP = _words_regex(ZERO_EXPERIENCE_WORDS)
_UPPER_BOUND = re.compile(r"<|" + _words_regex(UPPER_BOUND_WORDS).pattern)
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def _text(value):
    """Any value -> single-spaced string ('' for None)."""
    return " ".join(str(value).split()) if value is not None else ""


def load(path=DEFAULT_PATH):
    """Read the jobs file. Works from any working directory; fails loudly on a bad file."""
    with open(path, encoding="utf-8") as f:
        jobs = json.load(f)
    if not isinstance(jobs, list):
        raise ValueError(f"{path}: expected a JSON list of jobs, got {type(jobs).__name__}")
    return jobs


def normalize_city(city):
    c = _text(city)
    return CITY_ALIASES.get(c.lower(), c.title())


def min_years(experience):
    """Smallest number of years a post accepts. 'Fresher'/'Internship' = 0.
    Ranges take the lowest number, months are converted to years, unparseable -> None."""
    e = _text(experience).lower()
    if not e:
        return None
    if _ZERO_EXP.search(e):
        return 0
    nums = [float(n) for n in _NUMBER.findall(e)]
    if not nums:
        return None
    if len(nums) == 1 and _UPPER_BOUND.search(e):
        return 0
    low = min(nums) / (12 if "month" in e else 1)
    return int(low) if low == int(low) else round(low, 2)


def is_fresher(job):
    """A post is for freshers if it accepts 0 or 1 years."""
    y = min_years(job.get("experience"))
    return y is not None and y <= FRESHER_MAX_YEARS


def _is_tracking(param):
    p = param.lower()
    return p.startswith(TRACKING_PARAM_PREFIXES) or p in TRACKING_PARAMS


def _clean_url(url):
    """Canonical URL: tracking params and #fragment removed, host lowercased, no trailing slash."""
    p = urlsplit(_text(url))
    query = sorted((k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if not _is_tracking(k))
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), urlencode(query), ""))


def _identity(job):
    """What makes two records the same post: the canonical URL. Without a URL, fall back to
    company + title + city ignoring case (the data has many *different* posts sharing those)."""
    if _text(job.get("url")):
        return _clean_url(job["url"])
    return (_text(job.get("company")).lower(), _text(job.get("title")).lower(), normalize_city(job.get("city")).lower())


def dedupe(jobs):
    """Remove the same post listed twice (same URL ignoring tracking params). Keeps the first copy."""
    seen, out = set(), []
    for j in jobs:
        k = _identity(j)
        if k not in seen:
            seen.add(k)
            out.append(j)
    return out


def _clean(jobs, fresher_only=True):
    """Shared pipeline: drop non-dict records, filter freshers BEFORE dedupe (so a senior copy
    can never knock out the fresher post), dedupe, normalize city. Returns new dicts."""
    pool = [j for j in jobs if isinstance(j, dict) and (not fresher_only or is_fresher(j))]
    return [dict(j, city=normalize_city(j.get("city"))) for j in dedupe(pool)]


def fresher_feed(jobs):
    return _clean(jobs, fresher_only=True)


def _posted_on(job):
    """Sort key: ISO date string; missing or malformed dates sort as oldest."""
    d = _text(job.get("posted_on"))[:10]
    return d if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) else ""


def search(jobs, city=None, role_contains=None, fresher_only=True):
    """Clean the jobs, then filter by city (aliases and case ignored) and by a piece of the
    title (case ignored). Blank filters mean 'no filter'. Returns new dicts, newest first;
    posts with the same date keep their original order."""
    out = _clean(jobs, fresher_only=fresher_only)
    want_city = normalize_city(city).lower()
    if want_city:
        out = [j for j in out if j["city"].lower() == want_city]
    want_role = _text(role_contains).lower()
    if want_role:
        out = [j for j in out if want_role in _text(j.get("title")).lower()]
    return sorted(out, key=_posted_on, reverse=True)
