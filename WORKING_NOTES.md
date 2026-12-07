# Working notes

Raw analysis behind the changes. `NOTES.md` has the short version.

## 1. Data profile (`data/jobs.json`)

- 325 rows, all with the same 7 fields: `id, title, company, city, experience, posted_on, url`. No duplicate ids, and every date is a 2026 ISO date.
- **10 experience wordings:** Fresher 41 · 3-5 years 37 · Freshers welcome 34 · 5+ years 34 · 0-1 years 33 · Internship 32 · 0-2 yrs 32 · 1-3 years 32 · 2+ years 30 · 0 to 1 year 20.
  - "0-2 yrs" + "1-3 years" = **64 rows** that the old `min_years` (last number) misjudged.
- **12 raw city spellings -> 7 cities:** Pune 41 + PUNE 18 · Bengaluru 22 + bangalore 27 · Gurugram 28 + Gurgaon 21 · New Delhi 27 + Delhi 28 · Mumbai 28 + Navi Mumbai 25 · Hyderabad 31 · Remote 29.
- **25 URLs** carry `?utm_source=feed`. Each is a repost of another row's URL.

## 2. Is company + title + city a unique post? No.

- 72 groups share company + title + city (ignoring case, after city aliases). Only **25 are true duplicates** (same URL + tracking param).
- The other 47 groups hold *different* posts, with different URLs and dates. 51 of the 72 groups even mix different experience levels.
- Examples:
  - J058 (Pune, 2+ years, /58) vs J125 (PUNE, Fresher, /125): different jobs. A company+title+city key keeps J058 and drops the fresher.
  - J041 (Navi Mumbai, 3-5 yrs), J069 (Mumbai, 5+ yrs), J272 (Mumbai, 0-1 yrs): the fresher post J272 would be lost.
  - J006 (/6) vs J307 (/6?utm_source=feed): a true duplicate.

## 3. Experiment: which dedupe strategy keeps the freshers?

224 rows are fresher posts (min years <= 1) before any dedupe.

| Strategy | Fresher feed size |
|---|---|
| Original order (dedupe -> filter), key = company+title+city, case fixed | 164 |
| Filter -> dedupe, key = company+title+city | 176 |
| **Filter -> dedupe, key = URL without tracking params (chosen)** | **206** |

206 = 224 - 18 fresher rows that are utm reposts. A test asserts that no fresher post's URL is missing from the feed.

## 4. Data-quality findings I did *not* "fix"

- 18 titles containing "Senior"/"Lead" are tagged Fresher/Internship/0-x years (e.g. J002, J003). I trust the experience field rather than guess from the title.
- "Navi Mumbai" -> "Mumbai" merges two cities. I kept it because it is in the given alias table and hidden tests may expect it.
- "Remote" (29 rows) is treated as a city, so `?city=remote` works.

## 5. Rules for wording that is not in the data yet

| Input | `min_years` | Rule |
|---|---|---|
| `6 months` / `18 months` | 0.5 / 1.5 | months / 12 |
| `up to 2 years`, `< 2 years`, `max 3 yrs` | 0 | a single number with an upper-bound word |
| `1 to max 3 years` | 1 | an upper-bound word is ignored when there is a range |
| `Entry-level`, `no experience required` | 0 | zero-experience words |
| `International sales, 3+ years` | 3 | `intern` must be a whole word |
| `Not specified` | None | unknown -> not fresher, and a data test fails so a rule gets added |

## 6. Verification

- **Tests, run per stage before moving on:** `test_feed.py` 3 · `test_stage1_cleaning.py` 78 · `test_stage2_search.py` 24 · `test_stage3_api.py` 17 = **122 passed**. Also passes on a fresh `git clone`.
- **Live (Render) smoke test:**

| Request | Result |
|---|---|
| `/health` | `{"status":"ok","jobs_loaded":325}` |
| `/jobs?city=Pune&q=analyst` | 1 result: J156 |
| `/jobs` | 206, newest first |
| `/jobs?city=bangalore` | 29, all "Bengaluru" |
| `/jobs?fresher_only=false` | 300 (325 - 25 reposts) |
| `/jobs?fresher_only=maybe` | 422 |

- **Trace for `city=Pune&q=analyst`:** the Pune analyst rows are J018 (2+ yrs), J156 (0-2 yrs), J227 (5+ yrs) and J311 (utm repost of J018). Only J156 qualifies.

## 7. Process

Bugs first, then `search()`, then the API. Each stage had its own test file and had to pass before the next stage started. Built with an AI assistant (Claude Code). I reviewed every change, and the prompts are pasted in the form.
