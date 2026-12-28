# Review of the paper, version 7

Reviewed 27 December 2026: `docs/paper/ieee_v7/paper_v7_*`, ten pages, commit 1887a75. I read the whole text again as a new reviewer, recalculated the three new experiments from the raw files with my own code, checked the new reference and searched again for similar work. I did not change the paper or the results.

## 1. Verdict

**Overall: 8 out of 10, the same as version 6.2, but on stronger evidence.** The paper is a good candidate for COMPSAC 2027. Acceptance is not certain.

The three new experiments are real, well planned and correctly reported. The score does not go above 8 for two reasons:

1. **The new evidence also narrowed the main claim.** Generated questions save search time on the websites and the Stack Exchange sites, but on the third data set they are slower than borrowed queries.
2. **An unfavourable fact has disappeared again.** The abstract and the conclusion say that generated questions serve 1.84 times the queries of the fixed value 320. They no longer say that 320 brings more customers to the target. Version 6.2 said this.

In my last review I wrote that a score above 8 needs new evidence, such as a second generator. That evidence is now there, and I give credit for it under experiment design. It was necessary, but it is not enough alone.

## 2. Ratings

| Part | V6.2 | V7 | Why |
|---|---|---|---|
| Topic | 8 | 8 | Unchanged |
| Problem statement | 8 | 8 | Unchanged |
| New contribution | 7 | 7 | Better supported, but the methods are simple and the time gain is limited to some customers |
| Experiment design | 8 | **9** | A second generator chosen before seeing its output, a third data set, a load test of the main advice, and predictions written first |
| Data | 7 | 7 | Still no real customer log |
| Results: correctness | 9 | 9 | All new results match my recalculation |
| Results: strength | 8 | 8 | The share of customers on target holds up well; the time gain does not hold everywhere |
| Statistics | 8 | 8 | Uncertainty ranges added to the main comparison |
| Figures and tables | 7 | 7 | New Figure 6 is clear; the paper is still dense |
| Writing | 8 | 8 | Better title and order |
| Honesty about limits | 9 | **8** | The failed prediction is reported openly, but the fact about 320 is missing from the abstract and conclusion |
| Related work | 8 | 8 | Still good |
| Conclusions fit the data | 8 | 8 | The advice is limited to the cases where it works |
| **Overall** | **8** | **8** | **Stronger evidence, narrower claim, one fact to restore** |

The scores are my judgement, not a measurement.

## 3. Were my points from version 6.2 fixed?

| Point | Fixed? |
|---|---|
| Main advice had no test with many users | **Yes.** Tested with 16 users at once |
| Title and order favoured borrowing | **Yes.** New title, and generated questions come first |
| Borrowed queries for very large customers sounded too safe | **Yes.** The advice now says that no method was reliable for the very largest customers on every data set |
| Uncertainty ranges for the main comparison | **Yes** |

## 4. Are the new results correct?

**Yes. Everything I recalculated matches, apart from small random differences.**

| Result | Paper | My result |
|---|---|---|
| Generator 1 on target: websites, sites, constructed | 97.7%, 99.3%, 97.8% | 97.7%, 99.3%, 97.9% |
| Generator 2 on target: websites, sites, constructed | 96.1%, 99.7%, 98.0% | 96.2%, 99.7%, 98.0% |
| Hardest case, generators 1 and 2 | 94.2%, 90.3% | 94.4%, 90.5% |
| Constructed: time against borrowed, generators 1 and 2 | 1.90 and 1.69 times | 1.86 and 1.62 times |
| 16 users: queries per second against 320, borrowed, learned | 1.84, 1.36, 1.17 times | 1.84, 1.36, 1.17 times |
| Slowest 5% of searches against 320 | 0.54 times | 0.54 times |
| Largest constructed customers: generators, borrowed, 320 | 96.2 and 95.5%, 90.2%, 93.8% | 96.4 and 95.4%, 90.4%, 93.8% |
| Ten largest websites: generators, borrowed, 320 | 93.2 and 91.7%, 96.7%, 95.0% | 93.5 and 91.6%, 96.8%, 95.0% |

I also checked:

- **Data quality:** 18 result files, with no duplicate rows and no missing recall values. No evaluation question of a customer was used to choose its setting.
- **Predictions:** by the project's own history, the plans were saved before the first run of each experiment. For example, the plan for the load test and second generator was saved at 21:36, and the first run started at 21:49. This history is private, so an outsider cannot confirm it. The paper says this.
- **The discarded load run:** another program was running at the same time. I compared it with the repeated run. It would have looked slightly **better** for generated questions (2.29 against 2.19 times 320 for the same model). Discarding it did not help the paper.
- **The count:** 43 predictions and 6 failures is correct.

## 5. What must be fixed

All of this is text. The last page has about half a column free.

| # | Problem | Fix |
|---|---|---|
| 1 | **The abstract and conclusion give the speed gain over 320, but not its price.** On the websites 320 brings 99.6% of the customers to the target, generated questions 97.7% | Add both numbers next to "1.84 times" in the abstract and the conclusion |
| 2 | **The 1.84 is partly the reward for accepting a lower share.** Compared with the learned setting, which reaches a similar share (97.2%), the gain is 1.17 times | Say this in one sentence in Section VII-C |
| 3 | **"Borrowed queries do so in all eighteen" is only true for the first runs.** In the paper's own Table VI the lowest value is 94.9%. That is a tiny miss, and my own draws give 95.2%, but the comparison "17 of 18 against all 18" depends on it | Write "in all eighteen in the first runs, and 94.9% in one case on new builds" |
| 4 | **Generator 2 passes narrowly on the websites.** Two of its five successes there are at 95.3% and 95.4%, so "17 of 18" sounds stronger than it is | Mention that two cases are close to the limit |

## 6. The best parts now

| Strength | Why it matters |
|---|---|
| **Generated questions reach the target with two different generators on three data sets** | The main result no longer depends on one tool |
| **The test that could have broken the advice was run, and its failure is reported** | Reviewers trust papers that do this |
| **Clear limits:** useful for customers with their own topics, not for random mixes | Tells readers when not to use it |
| **Stored documents mislead** at almost every site and website | Still the simplest and strongest message |

## 7. Is anything false or copied?

- I found no false result and no invented data. This is not a guarantee, because I did not rerun the experiments.
- The new reference (Ushio et al.) exists, and its title and authors match.
- I found no shared run of seven words with the eight related texts I compared. **A formal plagiarism scan is still needed.**
- Two new searches found no earlier work that uses generated questions to choose the search setting. The searches were limited.
- Format: 10 pages, US letter size, and no author names found in the anonymous copy.

## 8. What could bring it above 8?

| Step | Effect |
|---|---|
| Fix the four points in Section 5 | Honesty back to 9. The overall score stays about 8 |
| A real search log from a system with many customers | The biggest gain, but it needs an outside partner |
| A direct comparison with an existing tuning method | Would strengthen the contribution. The project log explains why PGTuner is hard to run: special software, no named licence, and it needs the customer's queries |
| A shorter, simpler paper with fewer methods | Would help writing and figures |

**My advice: fix the four points and then stop adding experiments.** The paper is ready for your supervisor. For COMPSAC, a clear paper is now worth more than another test.

## 9. What to do next

| # | Who | Task |
|---|---|---|
| 1 | Paper thread | Fix the four points in Section 5 |
| 2 | **You** | Read the paper fully yourself, because you must be able to explain every result |
| 3 | **You** | Read references 3, 12, 17, 22 and 24, and look through 23, 25 and 37 |
| 4 | **You** | Run a plagiarism scan through your university |
| 5 | **You and your supervisor** | Decide the licence, check the MS MARCO terms, and approve the final text |

COMPSAC's deadline for full papers is 31 January 2027.

Script: `review_check_2026-12-26_v7.py`.
