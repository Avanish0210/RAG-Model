# Full review of the paper, version 6.1

Reviewed 26 December 2026: `docs/paper/ieee_v6/paper_v6_1_*`, ten pages. I read the whole paper again as a new reviewer would, recalculated results from the raw files, checked the references and searched again for similar work. I changed nothing in the paper or the results.

## 1. Verdict

**The paper is good and publishable at a conference like COMPSAC 2027. Overall it stays at 7.5 out of 10.** Acceptance is not certain.

All corrections from the last review are properly made. But this full review found **two new problems** that a careful reviewer could raise:

1. **An important related paper is missing** (PGTuner, Section 4).
2. **The paper's own data do not support its final advice as well as a simpler one** (Section 5).

Both can be fixed with text and existing data. I should have found both in earlier reviews.

## 2. Ratings

| Part | V6 | V6.1 | Why |
|---|---|---|---|
| Topic | 8 | 8 | Practical and current |
| Problem statement | 8 | 8 | Clear: how do you tune search for a customer without a search history? |
| New contribution | 7 | 7 | The question still looks new, but one part is closer to earlier work than the paper says |
| Experiment design | 8 | 8 | Three data sets, three models, a fresh test set, a repeat, a load test |
| Data | 7 | 7 | Real questions and sites, but no real customer log |
| Results: correctness | 9 | 9 | Everything I recalculated matches |
| Results: strength | 8 | 8 | Clear effects, repeated on new data |
| Statistics | 8 | 8 | Uncertainty and spread are shown |
| Figures and tables | 7 | 7 | Clear, but the tables are dense |
| Writing | 8 | 8 | Clear sentences, but too many methods and numbers for one reading |
| Honesty about limits | 8 | **9** | The two lost facts are back in the abstract, and fixed 320 is now compared fairly |
| Related work (new row) | not rated | **6** | PGTuner and similar tuning papers are missing |
| Conclusions fit the data (new row) | not rated | **7** | Mostly, but the final advice is not the best-supported one |
| **Overall** | **7.5** | **7.5** | **Better honesty, but two new problems** |

The scores are my judgement, not a measurement.

## 3. What the paper does, and its best parts

Many companies keep each customer's documents in a separate part of one database. Search is fast but can miss results. One setting controls how hard the search tries. Choosing it needs example searches, which new customers do not have. The paper tests what can replace them.

| Best parts | Why they matter |
|---|---|
| **The common shortcut is misleading.** Testing with stored documents made search look better than it was at every one of 89 sites and at 99% or more of 130 websites | Strongest result, with a direct practical use |
| **Generated questions work well.** 97.8% of websites and 99.2% of sites reach the target | Needs no search history and no other customer's data. I found no earlier work that tests this |
| **Count customers, not queries.** Averaging all logs brings only 83.3% of the websites to the target, against 97.2% | Simple lesson that others can use |
| **A map of failures** for larger customers, other data and another model | Rare and useful |
| **31 predictions, five of them wrong and reported** | Builds trust |

**Highest impact:** the first two together. "Do not test with stored documents. Generate questions instead" is easy to remember and to use.

## 4. New problem 1: a missing related paper

**PGTuner** (Duan, Song, Yao and Liang, arXiv:2508.17886, August 2025) learns from earlier data sets how HNSW settings affect recall, and transfers that knowledge to a new data set to reach a chosen recall target. A search result lists it as a SIGMOD 2026 paper; please confirm this before citing it that way. It compares itself with VDTuner and with an older method, GMM, that also learns from earlier data sets.

This is close to the contribution "settings can be borrowed". The paper says it found no work that learns search settings **across tenants**. That may still be true, but a reviewer who knows PGTuner will ask why it is missing.

| | PGTuner | This paper |
|---|---|---|
| Learns from earlier data sets | Yes | Yes |
| Tunes how the index is built | Yes | No, only the search setting |
| Needs measurements on the new data set | Yes, when it differs from the earlier ones | No, for the learned value |
| Example queries | Uses query vectors as an input | Asks what to do when there are none |
| Many customers in one database, with a bound on the share that miss | Not its subject | Yes |

I read its main sections, not every detail. **Fix:** cite PGTuner, VDTuner and GMM, explain these differences in two or three sentences, and soften the claim.

## 5. New problem 2: the final advice

The paper advises: use the learned setting for normal customers, and generated or borrowed queries for the rest. Version 6.1 scores this advice, but does not compare it with the simplest alternative: **generated questions for every customer**.

| Method, 40 random customers with logs | Websites on target | Time | Groups below 95% | Sites on target | Time | Groups below 95% |
|---|---|---|---|---|---|---|
| Learned setting alone | 97.3% | 0.67 ms | 17% | 96.6% | 0.97 ms | 36% |
| The paper's advice | 97.9% | 0.87 ms | 12% | 97.3% | 1.14 ms | 23% |
| **Generated questions for all** | **97.7%** | **0.70 ms** | **12%** | **99.2%** | **1.20 ms** | **1%** |
| Fixed 320 for all | 99.6% | 1.24 ms | 0% | 99.3% | 1.63 ms | 3% |

These are my own numbers from the project's raw files. The averages for the single methods are already in the paper, in different places.

**What this means:** on the websites, generated questions for everyone match the paper's advice and take less time. On the sites, they bring more customers to the target for almost the same time. They also need no customers with logs.

**What still speaks for the learned setting:** it costs nothing for a new customer, while generated questions need a language model and a test on each index. The generator also had an advantage on the websites, because it was trained on that data. In one of the six website cases, generated questions reach only 94.4%.

**Fix:** put this table in the paper and change the advice. For example: generate questions for each customer where that is possible, and use the learned setting where calibration for each customer is too expensive. The title and abstract could then give generated questions more weight. This comparison was made after seeing the results, so it must be marked as exploratory.

## 6. Are the results true?

I recalculated these from the raw files with my own code.

| Result | Paper | My result |
|---|---|---|
| Whole advice: websites, sites | 97.9%, 97.1% | 97.9%, 97.3% |
| Ten largest websites: generated, borrowed, 320 | 93.3%, 97.0%, 95.0% | 93.3%, 96.8%, 95.0% |
| Older load test, partitions against partial indexes (**first check**) | 5,183 and 2,834 per second | 5,183 and 2,834 |
| Calibrating all 89 sites (**first check**) | 72 and 122 seconds | 71 and 121 seconds, without small overheads |
| Prepared statements: recall of the smallest customers | 1.00 to 0.70 | 1.00 to 0.70 |
| Prepared statements: slowest 5%, partial indexes | 1.3 to 280 ms | 1.3 to 280 ms |
| Half precision, speed gain by size | 3.7, 4.3 and 1.2 times | 3.7, 4.3 and 1.2 times |

The main results of Sections V and VI matched in my earlier reviews. **I found no invented data and no claim that contradicts the saved results.** This is not a guarantee that no error exists: I did not rerun the experiments.

## 7. Is anything copied?

| Check | Result |
|---|---|
| Text against eight related papers, PGTuner included | No shared run of seven words |
| References | All 33 exist. Titles and first authors match for the papers I looked up |
| Existing tools (HNSW, conformal risk control, doc2query) | Cited, and the paper says they are not new |
| AI use | Stated clearly, as COMPSAC requires |
| Formal plagiarism scan | **Still not done.** My check does not replace it |

## 8. Weak points that remain

| Weak point | Can it be fixed now? |
|---|---|
| Related work misses PGTuner, VDTuner and GMM | **Yes, text** |
| Final advice not compared with generated questions for all | **Yes, existing data** |
| The conclusion mentions the speed gain over 320, but not that 320 reaches more customers | **Yes, one sentence** |
| "Generated questions did this well on both corpora" is slightly too strong: 94.4% in one case, 93.3% for the ten largest websites | **Yes, a few words** |
| Very dense: many methods, 31 predictions and hundreds of numbers | Partly. The table of predictions could go into extra online material |
| No real log from a system with many customers | No, needs an outside partner |
| One laptop, one question generator, largest customer about 206,000 documents | Only with new experiments |

Format: 10 pages, which is COMPSAC's limit, US letter size, and no author names found in the anonymous copy. The last page has some free space.

## 9. Can it be published?

| Venue | Opinion |
|---|---|
| COMPSAC 2027 or similar | **Yes, realistic and above the borderline**, after the fixes in Sections 4 and 5 |
| Workshop on databases or AI systems | Very likely suitable |
| Top database venues (VLDB, SIGMOD) | Unlikely without a real log, larger data and a comparison with PGTuner |

If both problems are fixed well, related work and conclusions should rise, and an overall score of 8 is possible. I cannot promise it before seeing the new text.

## 10. What to do next

| # | Who | Task |
|---|---|---|
| 1 | Paper thread | Add PGTuner, VDTuner and GMM, and soften the claim |
| 2 | Paper thread | Add "generated questions for all" and change the advice |
| 3 | Paper thread | Correct the two sentences in the conclusion |
| 4 | **You** | Read references 3, 12, 17 and 22, and PGTuner, because you must be able to explain the differences |
| 5 | **You** | Run a plagiarism scan through your university |
| 6 | **You and your supervisor** | Decide the licence, check the MS MARCO terms, and approve the final text |

COMPSAC's deadline for full papers is 31 January 2027.

Script: `review_check_2026-12-26_v6_1.py`.
