# Third review: what changed in version 3

Reviewed 26 December 2026: `docs/paper/ieee_v3/`. This is a check of the changes from version 2. The full review is `independent_review_2026-12-26_v2.md`, and its points on originality and data still apply.

## 1. Verdict

**The overall score stays at 6.5 out of 10.** Version 3 is more honest and harder for a reviewer to attack. No new evidence was added, and the paper now says itself that its method does not beat a good fixed setting.

## 2. Ratings

| Part | Version 1 | Version 2 | Version 3 | Why |
|---|---|---|---|---|
| Topic | 8 | 8 | 8 | Unchanged |
| Problem statement | 8 | 8 | 8 | Unchanged |
| New contribution | 5 | 6 | 6 | Clearer, but its new main claim is not tested yet (Section 5) |
| Experiment design | 7 | 8 | 8 | One extra check on existing data, no new runs |
| Data | 6 | 6 | 6 | Unchanged |
| Results: correctness | 9 | 9 | 9 | The changed numbers I recalculated match |
| Results: strength | 6 | 6 | 6 | The simple rival is now stated openly |
| Statistics | 7 | 7 | 7 | The missing interval was added. Some average times depend on one tenant (Section 4) |
| Figures and tables | 7 | 7 | 7 | Fig. 3 is fixed. Table V is still dense |
| Writing | 8 | 8 | 8 | The abstract is shorter and clearer |
| Honesty about limits | 9 | 9 | 9 | Already high, now better still |
| **Overall** | **6** | **6.5** | **6.5** | **A safer paper, not a stronger result** |

## 3. Were my points on version 2 fixed?

| Point | Status |
|---|---|
| State the fixed ef_search 320 result | **Fixed** in the abstract, contributions, Section V-E, Table V, discussion and conclusion |
| Correct "the best substitute we tested" | **Fixed** |
| Interval for the pooled setting | **Fixed** (91.2% to 99.0%) |
| Shorter abstract | **Fixed** |
| Fig. 3 axis | **Fixed.** All points are visible |
| Plagiarism scan, licence, code archive | **Open.** These need the authors |
| nomic prefixes, real search log, larger tenants | **Open.** These need new runs |

The anonymous PDF and Word file still contain no author names.

## 4. Is the average 2.70 or 2.80 ms?

**Both measure the same thing, and 2.80 is not a mistake.** Each is an average over random choices of 50 borrowed queries. The paper used 50 random choices per tenant, and I used 30.

| Calculation | Average for borrowed queries |
|---|---|
| Paper, version 3 | 2.80 ms |
| The project's own second random draw (margin study) | 2.75 ms |
| My second review | 2.70 ms |
| Project code repeated 40 times, 2,000 choices per tenant | **2.72 ms** (single repeats 2.66 to 2.77) |
| My own code, 600 choices per tenant | **2.71 ms** |

So **about 2.7 ms** is the better value, and the paper's draw came out slightly high. Almost all of the gap comes from one constructed tenant with 205,239 documents. When the method falls back to the exact scan there, a search takes about 270 ms. With nomic at 0.98 this happened in 22 of the paper's 50 choices, against about 12 of 50 on average.

The conclusion does not change: fixed 320 takes 2.11 ms and is faster on average.

**Suggested changes:**

- Repeat the random choice more often, for example 2,000 times, and update the times. The two affected cells in Table V are constructed nomic at 0.98 (2.78, about 2.2 with more choices) and constructed marco at 0.98 (2.35, about 1.9).
- Say that one very large tenant dominates these averages.
- Section V-F says that the margin takes "5.8 times" as long with marco at 0.98. Table V gives 11.58 against 2.35 ms, which is 4.9 times. The two come from different random draws. More choices would remove this mismatch.

## 5. The new main claim needs evidence

Version 3 says that borrowed queries are a way to "find or check" a setting. The paper does not test the *check*. I tested it on your raw data: 50 borrowed queries judge a given setting for each tenant, and the tenant's own held-out queries give the true answer. All twelve cases are counted together.

| Setting being checked | Bad settings wrongly approved: stored vectors | Bad settings wrongly approved: borrowed queries | Good settings approved: borrowed queries |
|---|---|---|---|
| Default, ef_search 40 | 75% | **0.1%** | 17.5% |
| Fixed 240 | 84% (few cases) | 22% (few cases) | 82% |
| Fixed 320 | 89% (few cases) | 31% (few cases) | 88% |

- **Good news:** with the default setting, borrowed queries caught nearly every tenant that was below target. Stored vectors missed three out of four. This could be the strongest argument for your method.
- **Limit 1:** borrowed queries are too strict. On the real sites at 0.98 they reject fixed 320 for about 30% of tenants with arctic and marco, although it is good enough for 97 to 100% of them.
- **Limit 2:** only 14 of 1,638 checks at 320, and 20 at 240, involve a truly bad setting. The percentages marked "few cases" are therefore weak evidence.

This check is exploratory, because I made it after seeing the results. The same tenants also appear in several of the counts. If you use it, let the paper's own code repeat it, and describe it as exploratory.

## 6. What to do next

| # | Priority | Task | New database runs? |
|---|---|---|---|
| 1 | High | Add the check from Section 5, with its two limits | No |
| 2 | High | Repeat the random choices more often and update the times | No |
| 3 | High | Plagiarism scan, licence, anonymous archive | No |
| 4 | Would help most | A real search log, larger tenants or another machine | Yes |

## 7. Can it be published?

The answer is the same as for version 2: **realistic at COMPSAC 2027 and similar conferences, not certain, and unlikely at top database venues.** Task 1 could make the contribution clearer. I would judge the score again after seeing it in the paper.

Scripts: `review_check_2026-12-26_v3.py` (Section 5) and `review_check_2026-12-26_v3_time.py` (Section 4).
