# Review of the paper, version 6.2

Reviewed 26 December 2026: `docs/paper/ieee_v6/paper_v6_2_*`, ten pages, commit 83f3e37. I read every changed passage, compared the abstract, results, advice and conclusion with each other, and recalculated the new table from the raw files with my own code. The unchanged parts were covered by my full review of version 6.1. I did not change the paper or the results.

## 1. Verdict

**Overall: 8 out of 10, up from 7.5.** Both problems that held version 6.1 back are properly fixed. The paper is a good candidate for COMPSAC 2027. Acceptance is still not certain.

The score rises because the paper now cites its closest rivals and gives advice that its own data support. It does not rise because of new evidence: no new experiment was run.

One new gap follows from the changed advice: **generated questions are now the main advice, but they were never part of the test with many users at once**, and the paper does not say so.

## 2. Ratings

| Part | V6.1 | V6.2 | Why |
|---|---|---|---|
| Topic | 8 | 8 | Unchanged |
| Problem statement | 8 | 8 | Unchanged |
| New contribution | 7 | 7 | Described more accurately, but not larger |
| Experiment design | 8 | 8 | No new experiment |
| Data | 7 | 7 | Still no real customer log |
| Results: correctness | 9 | 9 | The new table matches my recalculation |
| Results: strength | 8 | 8 | Unchanged |
| Statistics | 8 | 8 | The new table has no uncertainty ranges, but the main conclusion holds (Section 4) |
| Figures and tables | 7 | 7 | The short predictions table is better; the paper is still dense |
| Writing | 8 | 8 | Clear, but the title and order still favour the old advice |
| Honesty about limits | 9 | 9 | Says openly that the advice was formed after seeing the results |
| Related work | 6 | **8** | PGTuner, VDTuner and Oyamada et al. are cited and explained |
| Conclusions fit the data | 7 | **8** | The advice now follows the best-supported comparison |
| **Overall** | **7.5** | **8** | **Both main problems solved** |

The scores are my judgement, not a measurement.

## 3. Were my points fixed?

| Point from the 6.1 review | Fixed? | What I checked |
|---|---|---|
| Cite PGTuner, VDTuner and the older method (GMM) | **Yes** | Titles, authors and publication details match Crossref, the official register |
| Soften the claim of being first | **Yes** | The paper now says learning settings from other data is not new. It claims only the case without queries, "in our limited search" |
| Explain the difference from PGTuner | **Yes** | The description agrees with the parts of PGTuner I read. The paper also says it made no direct comparison |
| Compare with generated questions for everyone | **Yes** | New Table VI compares five methods on the same random groups |
| Change the advice, and mark it as exploratory | **Yes** | Stated in the abstract, Section VI-D, the advice and the conclusion |
| Say in the conclusion that fixed 320 reaches more customers | **Yes** | 99.6% is now given |
| Limit "did this well on both corpora" | **Yes** | The conclusion now gives the weak cases: 94.4% and 93.3% |
| Correct 97.1% to 97.3% | **Yes** | My value is also 97.3% |
| Shorten the predictions table | **Yes** | All 31 are counted (26 held, 5 failed), and all five failures are named |

## 4. Is the new table correct?

"Below" is the share of random groups in which fewer than 95% of the other customers reach the target.

| Method | Websites: paper / mine | Below: paper / mine | Sites: paper / mine | Below: paper / mine |
|---|---|---|---|---|
| Learned setting | 97.2 / 97.2 | 18.0 / 17.9 | 96.6 / 96.6 | 36.2 / 36.4 |
| Learned, generated for larger customers | 97.8 / 97.9 | 12.1 / 11.9 | 97.3 / 97.3 | 22.9 / 22.8 |
| **Generated for all** | 97.7 / 97.8 | 13.3 / 11.1 | 99.3 / 99.2 | 0.8 / 1.0 |
| Borrowed for all | 99.7 / 99.7 | 0.0 / 0.0 | 100 / 100 | 0.0 / 0.0 |
| Fixed 320 for all | 99.6 / 99.6 | 0.0 / 0.0 | 99.3 / 99.3 | 2.5 / 2.7 |

All search times agree within 0.02 ms. The small differences come from random draws.

**Is "generated questions do better" justified?** I added uncertainty ranges, which the paper does not have:

| Generated for all, against the old advice | Difference in customers on target | Search time |
|---|---|---|
| Websites | −0.1 points, range −1.4 to +1.4: a tie | 0.80 times, range 0.70 to 0.87: faster |
| Sites | +1.9 points, range +0.3 to +3.9: better | 1.05 times, range 0.87 to 1.22: a tie |

So the claim holds: generated questions win on one measure in each data set and tie on the other. Adding these ranges to the paper would make it stronger.

## 5. Do the abstract, advice and results agree?

Mostly yes. The numbers are consistent, and the small differences between Table VI and the text are explained. Three things remain:

| # | What I found | Fix |
|---|---|---|
| 1 | **The main advice has no result for many users at once.** That test covered the learned setting, borrowed queries and the fixed values, but not generated questions. A reader could assume that the 1.56 times gain applies to the advice | Say this clearly in Section VI-E and in the limits. Better: run the same test with generated questions, with the predictions written first |
| 2 | **The title and the order still tell the old story.** The title names only borrowing, and the list of contributions starts with it | Choose a new title and move generated questions up |
| 3 | **Advice step 5 sounds too safe.** It recommends borrowed queries for very large customers, but the paper shows that they can fail for the very largest | Add: "and check the result as soon as the customer has its own queries" |

A possible title: **"Tuning Vector Search for Tenants Without a Query Log: Stored, Generated and Borrowed Queries"**. It covers all options and does not promise too much.

## 6. Is anything false or copied?

- I found no false result and no invented data. This is not a guarantee, because I did not rerun the experiments.
- I found no shared run of seven words with the eight related texts I compared. **A formal plagiarism scan is still needed.**
- VDTuner and Oyamada et al. are cited from PGTuner's description and register data, and were not read in full. The project log says so. Someone should read them before submission.
- Format: 10 pages, US letter size, and no author names found in the anonymous copy.

## 7. What still limits the paper

No real log from a system with many customers, one laptop, one question generator in English, and simple methods built from known tools. These keep the contribution and data at 7. More rewriting will not raise the score much further. Going above 8 would need new evidence, such as a real customer log, a second question generator, or a direct comparison with PGTuner.

## 8. What to do next

| # | Who | Task |
|---|---|---|
| 1 | Paper thread | Fix the three points in Section 5 |
| 2 | **You** | Decide the new title |
| 3 | **You** | Read references 3, 12, 17, 22 and 24 (PGTuner), and at least look through 23 and 25 |
| 4 | **You** | Run a plagiarism scan through your university |
| 5 | **You and your supervisor** | Decide the licence, check the MS MARCO terms, and approve the final text |

COMPSAC's deadline for full papers is 31 January 2027.

Script: `review_check_2026-12-26_v6_2.py`.
