# Final review: version 4

Reviewed 26 December 2026: `docs/paper/ieee_v4/`, nine pages. The full review with originality and data is `independent_review_2026-12-26_v2.md`. This file gives the final ratings.

## 1. Verdict

**Version 4 is the best version. The overall score stays at 6.5 out of 10.** One part rises: the strength of the results goes from 6 to 7, because the paper now tests its main claim. The overall score does not rise, because the idea is still a modest step beyond earlier work, the data are the same, and the new test was made after the other results were known.

**It is ready for final checks by you and your supervisor. It fits COMPSAC 2027's page limit.**

## 2. Final ratings

| Part | V1 | V2 | V3 | V4 | Why (version 4) |
|---|---|---|---|---|---|
| Topic | 8 | 8 | 8 | 8 | Practical and current |
| Problem statement | 8 | 8 | 8 | 8 | One clear question |
| New contribution | 5 | 6 | 6 | 6 | Better supported, still modest |
| Experiment design | 7 | 8 | 8 | 8 | Good rivals and a fair new test |
| Data | 6 | 6 | 6 | 6 | Unchanged. No real search log |
| Results: correctness | 9 | 9 | 9 | 9 | My recalculation matches |
| Results: strength | 6 | 6 | 6 | **7** | A large, clear difference in the new test |
| Statistics | 7 | 7 | 7 | 7 | Averages are steadier, but key comparisons are exploratory |
| Figures and tables | 7 | 7 | 7 | 7 | Clear figures. Tables V and VI are dense |
| Writing | 8 | 8 | 8 | 8 | Clear and plain |
| Honesty about limits | 9 | 9 | 9 | 9 | Weak points are stated openly |
| **Overall** | **6** | **6.5** | **6.5** | **6.5** | **Near the borderline, leaning towards acceptance at a mid-level conference** |

The scores are my judgement, not a measurement. I also suggested the new test myself, so a fresh reader, such as your supervisor, should judge it too.

## 3. The new test (Section V-F)

The question is: can borrowed queries tell whether a given search setting is good enough? I recalculated the table with my own script from the raw data.

| Result | Paper | My result |
|---|---|---|
| Cases where the default setting is too low | 679 of 1,638 | 679 of 1,638 |
| Wrongly approved by stored vectors | 75.3% | 75.4% |
| Wrongly approved by borrowed queries | 0.2% | 0.2% |
| Wrongly approved by a tenant's own 50 queries | 2.4% | 2.4% |
| Good defaults approved by borrowed queries | 17.6% | 17.7% |
| Real sites, all settings: bad ones approved, stored / borrowed | 85.8% / 0.0% | 85.9% / 0.0% |
| Average time, borrowed queries per tenant | 2.73 ms | 2.74 ms |

- **Good:** borrowed queries almost never approve a bad default. Stored vectors approve three out of four.
- **Limit:** they also reject most good defaults, so a rejection says little. The paper says this.
- **Limit:** for a few very large constructed tenants they approve settings that are too low. The paper says this too.

My points on version 3 are fixed: the check is tested, the averages use 2,000 random choices, and the text and Table V now agree.

## 4. Does it fit COMPSAC 2027?

These rules come from the official [COMPSAC 2027 information for authors](https://ieeecompsac.computer.org/2027/information-for-authors/), read on 26 December 2026.

| Rule | COMPSAC 2027 | Version 4 |
|---|---|---|
| Length of a full paper | 10 pages, including references, figures and tables | **Fits:** 9 pages |
| Extra pages | Up to 2, at 125 US dollars each | Not needed |
| Short or workshop paper | 6 pages | Too long for these |
| Paper size | US letter | **Fits** |
| Review | Double-blind: no names, and no references that reveal the authors | Anonymous copy exists. I found no author names in it |
| AI use | Name the system, list the sections that use it and explain the level of use | **Partly.** The system and tasks are named, but the sections are not listed |
| Similarity check | Papers are screened with IEEE CrossCheck | Run your own scan first |
| Full-paper deadline | 31 January 2027 | About five weeks left |

The rules can still change, so read the page again before you submit.

## 5. What is left

| # | Task | Who |
|---|---|---|
| 1 | Run a plagiarism scan (Turnitin or iThenticate) | You |
| 2 | Read references [3], [12] and [17] in full, and be able to explain every experiment | You and your co-author |
| 3 | Decide the licence for the code and data, then prepare an anonymous archive | You decide, then I or the paper thread can prepare it |
| 4 | Name the sections in the AI statement, for example "all sections" | Small text change |
| 5 | Repeat the check on new data, such as a real search log | Optional. It would help the score most |

I would stop polishing the text now. More rewriting will not raise the score much. New data could.

## 6. Final answers

| Question | Answer |
|---|---|
| Is it a good topic? | Yes |
| Is it a good research paper? | Yes in method and honesty, modest in novelty |
| Does it contribute something? | Yes, one modest and useful finding |
| Are the results real? | They come from recorded experiments. My recalculations of the main calibration results match. I did not rerun the experiments, and I did not recalculate the load test |
| Is it copied? | I found no copied text in version 2, and later changes are the project's own results. A formal scan is still needed |
| Can it be published? | Realistic at COMPSAC 2027 or a similar conference, but not certain. Unlikely at top database venues such as VLDB or SIGMOD |

Script: `review_check_2026-12-26_v4.py`.
