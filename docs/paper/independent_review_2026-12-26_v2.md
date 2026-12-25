# Second review: version 2 of "Borrowed Queries"

Reviewed 26 December 2026: the eight-page version in `docs/paper/ieee_v2/`, its new raw results, code and research log. The first review is `independent_review_2026-12-26.md`. This review changed nothing in the paper, the results or the database.

## 1. Verdict

**Version 2 is better: 6.5 out of 10, up from 6. It is still close to the borderline, now leaning towards acceptance at a mid-level applied conference. One important point should be fixed before you submit.**

- **What improved:** a third embedding model, a fair comparison with a simple rival, a tested procedure and a measured calibration cost.
- **What did not improve:** the core idea is still a modest step beyond earlier work, and the two data sets are the same.
- **The point to fix:** your own data show that one fixed setting, ef_search 320 for every tenant, also reaches the goal in all twelve test cases, without any calibration. The paper only hints at this. A careful reviewer will find it.

| Term | Meaning |
|---|---|
| Tenant | One customer whose documents stay separate from the others |
| Recall | The share of the true nearest documents that the search finds. The targets are 0.95 and 0.98 |
| ef_search | The search effort. Higher finds more and takes longer |
| Borrowed queries | Real queries of other tenants, used to choose ef_search |
| Stored vectors | The tenant's own documents, used as if they were queries |
| Margin of 4 | The setting chosen on stored vectors, multiplied by four |
| arctic, nomic, marco | The three embedding models. marco is new |
| Twelve cases | 2 data sets x 3 models x 2 targets |

## 2. Ratings, old and new

| Part | Version 1 | Version 2 | Why |
|---|---|---|---|
| Topic | 8 | 8 | Unchanged: practical and current |
| Problem statement | 8 | 8 | Unchanged: one clear question |
| New contribution | 5 | **6** | The finding now holds for three models on real sites, with its price and its rivals |
| Experiment design | 7 | **8** | Rival, procedure and calibration cost added. The third model was chosen, and its predictions written, before its runs |
| Data | 6 | 6 | Better described, but the same data. Still no real search log |
| Results: correctness | 9 | 9 | My recalculation matches again |
| Results: strength | 6 | 6 | The warning is stronger, but the simple rivals turned out stronger too |
| Statistics | 7 | 7 | Unchanged. Several "at least 95%" claims are point estimates |
| Figures and tables | 7 | 7 | Table I helps. Table V is useful but dense |
| Writing | 8 | 8 | Clear. The abstract is heavy with numbers |
| Honesty about limits | 9 | 9 | Four failed predictions are shown |
| **Overall** | **6** | **6.5** | **Better, near the borderline** |

The scores are my judgement, not a measurement.

## 3. Were the earlier problems fixed?

| # | Problem in the first review | Status |
|---|---|---|
| 1 | Simple rival missing | **Fixed.** Margins of 2, 3 and 4 were tested on all three models |
| 2 | Need for the method unclear | **Partly fixed.** The message is better, but the fixed-setting result needs a plain statement (Section 5) |
| 3 | Only one model shows a large effect | **Mostly fixed.** marco shows it on the real sites, but only weakly on the constructed tenants |
| 4 | Procedure untested | **Fixed** on the recorded data |
| 5 | Calibration cost missing | **Fixed.** 72 and 122 seconds for all 89 sites |
| 6 | Baselines run but not mentioned | **Fixed** |
| 7 | nomic used without its prefixes | **Listed as a limit**, not repeated |
| 8 | "Close to" the default in the abstract | **Fixed.** Both numbers are given |
| 9 | Code and data only promised | **Still open.** The licence is undecided |
| 10 | Old reference versions | **Fixed.** The two new VLDB entries match the publisher's record |
| 11 | "Built" and "constructed" mixed | **Fixed** |

## 4. Good and bad qualities now

| Good | Bad |
|---|---|
| Stored vectors gave a recall that was too high at all 89 real sites, with all three models | On the constructed tenants this error is small for nomic and marco |
| Borrowed queries brought at least 95% of tenants to the target in all twelve cases | A fixed ef_search 320 did so too (Section 5) |
| A prediction that failed against the authors' own method is printed | With marco, borrowed queries take 4.3 to 8.1 times as long as settings from a tenant's own log |
| Calibration is cheap | Among the largest constructed tenants, only 86 to 87% reach 0.95 with marco and arctic |
| The abstract itself says that simpler methods come close | Still one laptop, tenants of modest size, and question titles in place of real searches |

**Best research part:** Section V-B with Fig. 3. It now covers three models, including one whose model card names no Stack Exchange text.

**Most impact:** the plain warning, "do not tune on your stored documents as they are", with evidence from 89 real sites.

## 5. The most important remaining problem

I calculated every fixed setting for all twelve cases from your raw data.

| Method, no query log needed | Cases with at least 95% of tenants on target | Worst case | Average time over the twelve cases |
|---|---|---|---|
| Default, ef_search 40 | 2 of 12 | 0% | 0.48 ms |
| One pooled borrowed setting | 7 of 12 | 34.7% | 0.86 ms |
| Fixed ef_search 240 | 11 of 12 | 94.7% | 1.71 ms |
| **Fixed ef_search 320** | **12 of 12** | **96.6%** | **2.11 ms** |
| Borrowed queries, per tenant | 12 of 12 | 95.5% | 2.70 ms |
| Stored vectors, margin 4 | 10 of 12 | 93.2% | 2.92 ms |
| Stored vectors, margin 5 | 12 of 12 | 98.8% | 4.31 ms |

**What the paper says now:** the smallest sufficient fixed step "runs from 40 to 320". That is true. It also means that 320 is enough everywhere, and the paper does not say so. Section VI adds that a margin is "the best substitute we tested" when no real queries exist. A fixed 320 did at least as well in these data, so that sentence should change.

**To be fair to your method:**

- I found 320 only by looking at the final results. Nobody could have known it in advance, and it may fail for other models or larger tenants.
- Borrowed queries reached 100% on the real sites in all six cases. Fixed 320 reached 96.6 to 100%.
- Borrowed queries were faster in the other six cases, mostly on constructed tenants.

**What to write:** state the 320 result openly. Then say that borrowed queries are a way to *check or find* a safe setting for a new model, instead of trusting a number that worked for someone else. That claim is honest and still useful.

## 6. Are the results true?

I wrote a second script that reads only the raw files and uses no project code. It draws its own random samples, so small differences are expected.

| Claim in version 2 | Paper | My result | Status |
|---|---|---|---|
| Stored recall too high at every site, three models | 89 of 89 | 89 of 89 | Matches |
| marco recall on sites: stored / true / borrowed | .993 / .961 / .836 | .993 / .961 / .836 | Matches |
| marco, sites, 0.95: default / stored / borrowed | 73.6 / 76.0 / 100% | 73.6 / 76.0 / 100% | Matches |
| marco, sites, 0.98: default / stored / borrowed | 27.5 / 34.6 / 100% | 27.5 / 34.4 / 100% | Matches |
| marco, constructed, borrowed, 0.95 / 0.98 | 97.6 / 97.5% | 97.5 / 97.5% | Matches |
| Borrowed at least 95% in all twelve cases | Yes | Yes, lowest 95.5% | Matches |
| Margin 4 misses two cases, both arctic at 0.98 | 93.3 / 93.6% | 93.2 / 93.3% | Matches |
| Procedure equals per-tenant borrowed | within 0.1 points | same shares | Matches |
| Calibrating 89 sites | 72 / 122 s | 71.7 / 122.3 s in the run records | Matches |
| Two largest sites / the other 87, marco | 61 / 1.5 ms | 61.0 / 1.5 ms | Matches |
| marco, constructed, 0.98, borrowed time | 2.35 ms | 1.95 ms | Close. A few slow tenants move this average |
| Evaluation queries reused for calibration | None | None found | Matches |

Section IV has the same numbers as version 1. I checked the main ones in the earlier reviews. The load test is still not recalculated.

**Can you say "nothing is false or assumed"?** Not in absolute words. You can truthfully say: *"All reported numbers come from recorded experiments, and the main results were recalculated from the raw data."* I did not rerun the experiments.

Two claims need careful wording:

- "At least 95% of tenants" is a point estimate. Some intervals reach below 95%. The paper says this for borrowed queries on constructed tenants, but not for the pooled setting on the sites (95.7%, interval from 91.2%).
- The margin comparison for arctic and nomic was made after their results were known. The paper says so.

## 7. Was anything copied?

| Check | Result |
|---|---|
| Shared runs of seven words with four closely related papers | None |
| Known ideas | Cited. Loh and Lee [3] already showed that stored vectors mislead without a query log |
| Borrowed queries as the replacement | I found no earlier work in the first review. My search was limited, so do not write "we are the first" |
| New reference for marco | The model card exists and says what the paper reports |
| Anonymous PDF and Word file | No author names found |

**This is still not a formal plagiarism check.** Run Turnitin or iThenticate through your university. The paper also says that an AI system wrote the code and drafted the text. Keep that statement, check the venue's AI rules, and make sure both authors can explain every experiment.

## 8. What to do next

| # | Priority | Task | New runs? |
|---|---|---|---|
| 1 | High | State the fixed ef_search 320 result and correct "the best substitute we tested" | No |
| 2 | High | Run a formal plagiarism check, and read references [3], [12] and [17] in full | No |
| 3 | High | Decide the licence and prepare an anonymous code and data archive | No |
| 4 | Medium | Give the interval for the pooled setting on the sites | No |
| 5 | Medium | Shorten the abstract to three or four key numbers | No |
| 6 | Medium | Repeat nomic with its recommended prefixes | Yes |
| 7 | Would help most | Test on a real search log, larger tenants or another machine | Yes |
| 8 | Low | In Fig. 3, widen the axis so that the leftmost arctic points are not cut | No |

## 9. Can it be published?

| Venue type | Version 1 | Version 2 |
|---|---|---|
| Top database venues (VLDB, SIGMOD) | Unlikely | Still unlikely |
| COMPSAC 2027 and similar conferences | Possible but risky | **Realistic**, better after tasks 1 to 3 |
| Workshop or student track | Good chance | Good chance |

Nobody can promise acceptance. Check the official COMPSAC 2027 call for its page limit, double-blind rule and AI rule. Its website gives 31 January 2027 as the full-paper deadline.

## 10. Final answers

| Question | Answer |
|---|---|
| Is it a good topic? | Yes |
| Is it a good research paper? | Good in method and honesty, modest in novelty |
| Are the experiments good? | Yes, clearly better than in version 1 |
| Is the data good? | Stack Exchange is good; the constructed tenants are average |
| Does it contribute something? | Yes: one modest, useful finding with solid evidence |
| Is it copied? | I found no copied text. A formal check is still needed |
| Can it be published? | Yes, at a suitable venue. Do tasks 1 to 3 first |

Recalculation script: `docs/paper/review_check_2026-12-26_v2.py`.
