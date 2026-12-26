# Independent review of version 6

Reviewed 26 December 2026: `docs/paper/ieee_v6/`, ten pages. I read the changes, code, log and raw data, and recalculated the new results with my own script. I changed nothing in the paper or the results.

## 1. Verdict

**Version 6 scores 7.5 out of 10, up from 7.** Both new experiments answer weaknesses named in the last review, and both came out well. My recalculation agrees with them.

It is a **good candidate for COMPSAC 2027**, but acceptance is not certain. Before submission, the paper must restore two unfavourable facts that disappeared from the abstract and add one missing comparison (Section 5). This needs only text.

## 2. Ratings

| Part | V5 | V6 | Why |
|---|---|---|---|
| Topic | 8 | 8 | Practical and current |
| Problem statement | 8 | 8 | Clear |
| New contribution | 7 | 7 | Broader evidence, but the methods are still simple uses of known tools |
| Experiment design | 8 | 8 | Now tested with many users. Still one laptop, one question generator |
| Data | 7 | 7 | No new data set. Still no real customer log |
| Results: correctness | 9 | 9 | My recalculation matches |
| Results: strength | 7 | **8** | The time saving becomes real capacity, and generated questions work on a second data set |
| Statistics | 7 | **8** | The spread between operators is now shown, with a safer rule |
| Figures and tables | 7 | 7 | Fig. 6 is clear. One useful table was removed |
| Writing | 8 | 8 | Clear, but dense |
| Honesty about limits | 8 | 8 | Both corrections are properly made, but the abstract lost two unfavourable facts |
| **Overall** | **7** | **7.5** | **Two weaknesses answered with evidence** |

The scores are my judgement, not a measurement.

## 3. When were the six predictions saved?

**Before any result.** Times are Indian time on 26 December, from the saved history, file dates and the work record.

| Time | What happened |
|---|---|
| 18:10:12 | Settings for the load test chosen from old results |
| 18:10:49 | The program starts writing the questions for Stack Exchange |
| **18:20:33** | **All six predictions saved (H49 to H54)** |
| 18:21:00 | First small load test |
| 18:25:20 | First small test with generated questions |
| 18:27 to 19:13 | Three full tests with generated questions |
| 19:19 to 20:35 | Three full load tests |

The questions were already being written when the predictions were saved, but nothing had been measured with them. The paper's statement that the predictions "preceded every run" is fair.

**How much are they worth?** The three load predictions were fairly safe, because the single-search times were known. The paper says so. The prediction that generated questions would reach fewer sites than borrowed queries was also easy, because borrowed queries had already reached almost 100%. The most useful one is H52, that generated questions would work on the second data set.

## 4. New results, checked

| Result | Paper | My result |
|---|---|---|
| Searches per second, learned setting against 320, 16 users | 1.56 times | 1.56 times |
| Cases where the learned setting is faster | 5 of 6 | 5 of 6 |
| Slowest 5% of searches (p95), learned against 320 | 0.54 times | 0.54 times |
| Learned setting against borrowed queries, 16 users | 1.16 times | 1.16 times |
| With 1 and 32 users, against 320 | 1.51 and 1.64 | 1.51 and 1.64 |
| Generated questions, Stack Exchange: sites on target | 99.2%, worst case 98.4% | 99.3%, worst case 98.6% |
| Their time against borrowed queries | 1.20 and 3.31 ms | 1.19 and 3.31 ms |
| Larger half of customers, generated questions | 96.9% and 99.1% | 96.9% and 99.1% |
| Groups of 40 that miss the 95% goal: websites, sites | 18%, 36% | 18%, 36% |

I found no missing or duplicate rows, and no evaluation query was used to choose a setting. Small differences come from different random draws.

**Points to keep in mind about the load test:**

- One case pulls the average up. For nomic at 0.95 the learned setting is simply the default of 40. Without that case the gain over 320 is 1.40 times.
- In the losing case (arctic at 0.98) the learned setting is 480, so it is 19% slower than 320. That value is chosen by only 36% of the groups, so many operators would do better.
- The users and the server shared one laptop. The ratios are more reliable than the absolute numbers.
- Using 640 instead of the exact scan for three websites is disclosed and affects only the borrowed-query result for one case.
- Generated questions were not part of the load test.

## 5. Is the new recommendation supported?

The paper recommends testing the customer's own index when the customer is larger, the model is new, or few customers have a log. It calls generated questions the cheaper choice and borrowed queries the more cautious one.

**Mostly yes, as advice with limits.** The questions were tested separately with three models on two data sets, and reached at least 95% in 11 of 12 cases. Four limits matter:

| Limit | Evidence |
|---|---|
| **Fixed 320 is missing from the Stack Exchange comparison** | 320 reaches 99.3% of the sites at 1.63 ms, against 99.2% at 1.20 ms. At target 0.98, 320 is cheaper for two of the three models: 1.73 against about 2.3 ms (marco) and 1.29 against about 1.9 ms (arctic) |
| Less safe for the largest websites | For the ten largest, 93.4% on average, against 96.5% with borrowed queries (my own extra check, not in the paper) |
| Not always cheaper than borrowed queries | For nomic at 0.98 on the websites they take 1.17 against 0.99 ms. "On average" is correct |
| The full rule was never tested as one system | Learned setting for normal customers and generated questions for larger ones was not scored together |

For the single largest website, generated questions did better than borrowed ones (87% against 67% of draws). That is only one website, so it proves little.

**Must fix in the text:**

1. **Abstract.** Version 5.1 said that fixed 320 reaches 99.6% of the websites, and that borrowed queries "can fail for a very large tenant". Both facts are gone from the abstract. The body still has them. A reader of the abstract now sees that the learned setting is 1.56 times faster than a high fixed value, but not that the fixed value reaches more customers (99.6% against 97.2%).
2. **Section VI-D.** Add the 320 result for the Stack Exchange sites, including the two cases where it is cheaper.

## 6. The removed table and the two corrections

**The removed table hides nothing unfavourable.** It listed the slowest 5% search times by customer size, and the paper's preferred option, one partition per customer, was the fastest in every row. The text still gives its main numbers. What the reader loses is useful detail: an exact scan takes 245 to 471 ms for larger customers, and the planner's own choice takes 51 to 56 ms for customers with 0.1 to 1% of the documents. The last page has free space, so the table might fit again.

Two smaller limits were also cut: that the marco model is older and reads at most 384 tokens, and that the smallest nomic group had little quality left to lose. The first is worth restoring.

| Correction asked for in version 5 | Done? |
|---|---|
| Date of the sixth prediction, and the small test run | **Yes.** Stated in the method and limits sections. The log keeps the old line with a marked correction. The work record supports the statement that no recall value was printed from that run |
| Spread between groups of 40 customers | **Yes.** In the abstract, results and limits, marked as exploratory. The added rule "allow no miss" lowers the failing groups from 18% to 8%, and I get the same |

## 7. Format and originality

| Check | Result |
|---|---|
| Length | 10 pages, exactly COMPSAC's limit |
| Anonymous copy | No author names found in the PDF or Word file |
| Copied text | No shared run of seven words with the six related papers I compared |
| References | The same 33 as in version 5 |
| Formal plagiarism scan | **Still not done** |

## 8. What to do next

| # | Priority | Task | New runs? |
|---|---|---|---|
| 1 | Must | Restore the two facts in the abstract | No |
| 2 | Must | Add fixed 320 to the Stack Exchange comparison | No |
| 3 | Should | Score the full rule as one system, marked as exploratory | No, existing data is enough |
| 4 | Should | Restore the marco limit, and the table if it fits | No |
| 5 | Would help most | A real log from a system with many customers | Yes, and hard to get |

**For you:** run the plagiarism scan, read references [3], [12], [17] and [22] in full, and decide the licence. Check the MS MARCO terms before sharing that data.

## 9. Can it be published?

| Venue | Version 5 | Version 6 |
|---|---|---|
| COMPSAC 2027 or similar | Realistic, somewhat above the borderline | **Realistic, above the borderline** |
| Top database venues (VLDB, SIGMOD) | Unlikely | Still unlikely without a real log and larger tests |

Tasks 1 and 2 would bring honesty back to 9, but not raise the overall score. More tests on the same laptop would now add little. The paper is close to what this setup can show, so I would fix the text and prepare the submission.

**Not checked:** I did not rerun the experiments. I did not recalculate the older load test in the discussion (2,834 against 5,183 searches per second) or search again for new related papers.

Script: `review_check_2026-12-26_v6.py`.
