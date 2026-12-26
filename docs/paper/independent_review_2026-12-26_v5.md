# Independent review of version 5

Reviewed 26 December 2026: `docs/paper/ieee_v5/`, ten pages. I read the paper, code, log and raw data, and recalculated the new results with my own script. I changed nothing in the paper or the results.

## 1. Verdict

**Version 5 scores 7 out of 10, up from 6.5.** This is the first rise that comes from new evidence. The paper asks a newer question, tests the answer on new data, and reports where it fails.

It is now a **reasonable candidate for COMPSAC 2027**. Acceptance is not certain. Two statements must be corrected or added first (Sections 3 and 4). Both need only text and existing data.

## 2. Ratings

| Part | V4 | V5 | Why |
|---|---|---|---|
| Topic | 8 | 8 | Practical and current |
| Problem statement | 8 | 8 | Clear: what can a customer without a search history borrow from others? |
| New contribution | 6 | **7** | Learning a setting from other customers, plus a map of where it fails. Still a simple idea |
| Experiment design | 8 | 8 | A new test set and a repeat are strong. No test under load, one laptop |
| Data | 6 | **7** | Real search questions on 130 websites. Still not a real customer log |
| Results: correctness | 9 | 9 | My recalculation matches |
| Results: strength | 7 | 7 | The main result repeats, but fixed 320 reaches more customers and the saving is about half a millisecond |
| Statistics | 7 | 7 | Main predictions came before the data. The variation between operators is missing |
| Figures and tables | 7 | 7 | The new Figs. 4 and 5 are useful. The tables are dense |
| Writing | 8 | 8 | Clear, but many methods to follow |
| Honesty about limits | 9 | **8** | Limits are stated well, but an early test run is not mentioned and one prediction is dated wrongly. Easy to repair |
| **Overall** | **6.5** | **7** | **Better evidence and a better question** |

The scores are my judgement, not a measurement.

## 3. When was each prediction written?

"Five" and "8 of 9" are both right. Five predictions came first, one was added later the same day, and three more were added after the main test: 5 + 1 + 3 = 9. One of the nine failed (H42), so eight held.

Times are from the project's own saved history and file dates, in Indian time on 26 December.

| Time | What happened |
|---|---|
| 10:21 | Download of the new data starts |
| **10:25** | **H40 to H44 saved, with the method** |
| 10:35 to 10:50 | The data files finish downloading |
| 11:11 | The 130 websites are prepared |
| **11:29 to 11:32** | **Small test run on 4 of the 130 websites, with results saved** |
| **12:20** | **H45 saved** |
| 16:23 to 17:12 | The three full test runs |
| 17:14 to 17:15 | Main test scored |
| **17:17** | **H46 to H48 saved** |
| 17:40 | The analysis for H48 finishes |

| Statement | Correct? |
|---|---|
| H40 to H44 came before the new data was opened | **Yes, as far as files can show.** The download had not finished |
| H42 failed | **Yes**, and the paper says so clearly |
| The last three came after the main test was scored | **Yes**, and the paper says so |
| The size guard is exploratory | **Yes**, and the paper says so |
| 25 predictions in total, five failed | **Yes** |
| Method and predictions were fixed, "and only then" the websites were prepared | **Not for H45.** It was written more than an hour after the websites were prepared |
| H45 was added "before any run on the new data" (project log) | **No.** A small run had finished 48 minutes earlier |

**How serious is this?** Not very, but a paper that relies on honest predictions must get it right. The small run used one model and 4 websites, including the largest one. The log gives another reason for H45: results on the older Stack Exchange data. I cannot tell whether anyone looked at the small run's results before writing H45. The main result (97.2%) does not depend on H45. The code for the size test was also added at 12:20, but the main method did not change.

**Suggested text for the paper:** "Five of the predictions were written before the download had finished. A sixth was added after the hosts had been prepared and a small technical test on four of them had run, but before the full runs. Three more were added after the main test had been scored."

H46 and H47 are also weak evidence, because the scores already seen made them likely.

## 4. The main result, checked

My script reads only the raw files. It uses its own code and 1,000 random choices of the 40 logged customers.

| Result on the 130 websites | Paper | My result |
|---|---|---|
| One learned setting: customers on target, time | 97.2%, 0.67 ms | 97.2%, 0.67 ms |
| Borrowed queries | 99.7%, 0.91 ms | 99.7%, 0.91 ms |
| Fixed 320 | 99.6%, 1.24 ms | 99.6%, 1.24 ms |
| Learned setting, new customers larger than the logged ones | 86.4% | 86.4% |
| Learned setting after a change of model | 93.3% | 93.5% |
| Averaging the queries of all logs | 83.3% | 83.3% |
| Generated questions | 97.8%, 0.70 ms | 97.7%, 0.68 ms |
| Size guard | 97.7%, 0.84 ms | 97.8%, 0.85 ms |
| Second repetition, learned setting | 97.2%, 0.60 times borrowed | 97.1%, 0.62 times borrowed |
| Bad defaults approved: stored / borrowed | 89.6% / 0.0% | 89.6% / 0.0% |

I found no missing or duplicate rows, no evaluation query used for choosing a setting, and no repeated question text among the 55,937 questions.

**What the paper leaves out:** 97.2% is an average over many possible groups of 40 logged customers. A real operator has only one group. I counted how often one group gives fewer than 95% of the new customers on target:

| Data | Groups that miss the 95% goal |
|---|---|
| Websites, main test | 17% |
| Websites, repetition | 23% |
| Stack Exchange sites | 36% |

On the websites the result seldom falls far: below 90% in about 2 to 3% of groups. The paper does say that its rule bounds an average. It should also show this spread, because the abstract could otherwise be read as a promise to each operator.

## 5. Good and bad

| Good | Bad |
|---|---|
| The main test uses data that arrived after the method was fixed | Fixed 320 passes all six new cases and reaches more customers (99.6%) |
| The repetition gives nearly the same result | The learned setting saves about 0.57 ms per search. The paper does not show whether that matters under load |
| Failures are measured: larger customers, other data, other model | At least 19 customers with logs are needed |
| The authors' own complex method lost to the simple one, and the paper says so | The websites were grouped into customers by the authors |
| Counting customers instead of averaging queries is a useful, simple lesson | Generated questions do about as well and need no other customers. That test favours them, as the paper says |

**Best part:** Section VI-C with Fig. 5, which shows where a borrowed setting stops working. That is more useful to a reader than the 97.2% itself.

## 6. Originality and format

| Check | Result |
|---|---|
| Two new searches for the same idea | Nothing that learns a search setting across customers. The search was limited, so do not write "first" |
| Copied text | No shared run of seven words with six related papers |
| Six new references | All exist, and titles and authors match |
| Length | 10 pages, exactly COMPSAC's limit including references. The last page has free space |
| Anonymous copy | No author names found in the PDF or Word file |
| Formal plagiarism scan | **Still not done** |

## 7. What to do next

| # | Priority | Task | New database runs? |
|---|---|---|---|
| 1 | Must | Correct the timing of the predictions and mention the small test run (Section 3) | No |
| 2 | Must | Add the spread between groups of logged customers (Section 4) | No |
| 3 | Should | Test the settings with many users at once, to show what half a millisecond is worth | Yes, short |
| 4 | Should | Test generated questions on the Stack Exchange sites, which the generator was not built from | Yes |
| 5 | Would help most | A real log from a system with many customers | Yes, and hard to get |

**For you:** run the plagiarism scan, read references [3], [12], [17] and [22] in full, and decide the licence. MS MARCO is limited to non-commercial research, so check its terms before you share that data.

## 8. Can it be published?

| Venue | Version 4 | Version 5 |
|---|---|---|
| COMPSAC 2027 or similar | Realistic, near the borderline | **Realistic, somewhat above the borderline** |
| Top database venues (VLDB, SIGMOD) | Unlikely | Still unlikely without a real log and larger tests |

Tasks 1 and 2 would restore the honesty score and make the paper safer. They would not raise the overall score by themselves. Tasks 3 to 5 could, if the results are good.

**Not checked:** I did not rerun the experiments, and I did not recalculate the load test in the discussion. Section IV was checked in earlier reviews.

Script: `review_check_2026-12-26_v5.py`.
