# Independent review of "Borrowed Queries: Calibrating Per-Tenant Vector Search in PostgreSQL Without a Query Log"

Reviewed 26 December 2026: the six-page IEEE version (`docs/paper/ieee/`), its raw results, code and research log. This review changed nothing in the paper, the results or the database.

## 1. Verdict

**The paper can be submitted, but not yet. It needs a moderate revision first. As it stands I would score it 6 out of 10, which is borderline.** The earlier draft scored 5.

- **Is it honest?** Yes, as far as I could check. Every main result I recalculated from the raw data matched. I found no invented data.
- **Is it new?** Partly. The warning "do not tune on stored vectors" was published before you. Testing other tenants' queries as the replacement appears to be yours.
- **Biggest weakness:** one fixed setting for every tenant does about as well as your method in several cases, and is faster. The paper says so, but a reviewer will ask why the method is needed.
- **Where it fits:** a mid-level applied conference or a workshop. It is not strong enough for a top database venue such as VLDB or SIGMOD. Nobody can promise acceptance.

Some terms used below:

| Term | Meaning |
|---|---|
| Tenant | One customer whose documents must stay separate from the others |
| Recall@10 | The share of the true 10 nearest documents that the search finds |
| ef_search | The search effort. Higher finds more and takes longer |
| Calibration | Choosing ef_search by testing it on some queries |
| Stored vectors | The tenant's own documents, used as if they were queries |
| Borrowed queries | Real queries that belong to other tenants |
| arctic, nomic | The two embedding models. arctic has a recall problem; nomic mostly does not |

## 2. Ratings

| Part | Rating | Score | Reason |
|---|---|---|---|
| Topic | Good | 8/10 | Many companies keep many customers in one PostgreSQL database, so the question is practical |
| Problem statement | Good | 8/10 | One clear question: which queries can replace a missing query log? |
| New contribution | Average | 5/10 | A useful step beyond known work, not a new method |
| Experiment design | Good | 7/10 | Held-out queries, two models, two data sets, predictions written first. Simple rival methods are missing |
| Data | Average to good | 6/10 | The 89 Stack Exchange sites are strong. The constructed tenants are weaker |
| Results: correctness | Very good | 9/10 | My recalculation matches |
| Results: strength | Average | 6/10 | Large effect with arctic, small effect with nomic |
| Statistics | Good | 7/10 | Intervals are given. Those on constructed tenants are too narrow, as the paper admits |
| Figures and tables | Good | 7/10 | Honest axes and intervals. Figs. 4 and 5 are dense |
| Writing | Good | 8/10 | Clear, short and careful |
| Honesty about limits | Very good | 9/10 | Failed predictions and unfavourable comparisons are printed |
| **Overall** | **Borderline, can be improved** | **6/10** | |

The scores are my judgement, not a measurement.

## 3. Good and bad qualities

| Good | Bad |
|---|---|
| A clear message that a database operator can use | The main effect depends on one model. With nomic the default already reaches 0.95 for 96 to 98% of tenants |
| Tested on 89 sites with real owners, not only on constructed tenants | Fixed ef_search 120 reaches 0.95 for 97.9% (constructed) and 96.1% (sites). Your per-tenant method reaches 97.3% and 100%, and takes 1.6 to 2.7 times as long |
| Evaluation queries are kept apart from calibration queries. I found no overlap | Only 95 of 440 constructed pairs could be scored, mostly larger tenants. The paper is motivated by small tenants with no log |
| Three of eleven predictions failed, and all three are reported | The recommended five-step procedure was never tested as a whole |
| A "What is not new" paragraph gives credit to earlier work | No comparison with simple alternatives, such as stored vectors plus a safety margin, or generated queries |
| Limits are stated openly | The cost of calibration itself was not recorded |
| Raw results are kept for every query | One laptop, warm data, and at most 43,546 documents per site |

## 4. Main highlights

All values are for arctic and a recall target of 0.95.

| Finding | Constructed tenants | Stack Exchange sites |
|---|---|---|
| Tenants reaching the target with default settings | 21.1% | 62.4% |
| ... tuned on stored vectors | 31.5% | 62.4% |
| ... tuned on 50 of the tenant's own queries | 94.8% (64 pairs only) | 98.4% |
| ... tuned on borrowed queries, per tenant | **97.3%** | **100%** |
| Advantage of borrowed over stored | 65.8 points | 37.5 points |
| Average time with borrowed queries | 1.48 ms | 1.71 ms |

**The best research part is Section V-B with Fig. 3.** Stored vectors reported recall that was too high at all 89 sites, with both models. With arctic they reported 0.995 when the true value was 0.946. This is simple, consistent and easy to remember.

**What will create the most impact:**

1. The warning that a common shortcut gives false confidence on real sites.
2. The simple replacement, which almost always errs on the safe side: 98.9% of sites with arctic, 100% with nomic.
3. The failed predictions, because they make the rest easier to trust.

## 5. Are the results true?

I wrote a separate script that reads only the raw files and uses none of the project's code. It draws its own random samples, so small differences in the last digit are expected.

| Claim in the paper | Paper | My result | Status |
|---|---|---|---|
| Borrowed, 0.95, constructed / sites | 97.3% / 100% | 97.3% / 100% | Matches |
| Stored, 0.95, constructed / sites | 31.5% / 62.4% | 32.1% / 62.4% | Matches |
| Own log, 0.95, constructed / sites | 94.8% / 98.4% | 94.6% / 98.5% | Matches |
| One borrowed setting for all, 0.95 | 87.4% / 96.1% | 87.4% / 96.1% | Matches |
| Borrowed, 0.98 | 95.7% / 100% | 95.5% / 100% | Matches |
| Stored recall is too high at every site | 89 of 89 | 89 of 89 | Matches |
| Borrowed recall at or below the true value, arctic | 92.6% / 98.9% | 92.6% / 98.9% | Matches |
| Largest constructed tenants reaching 0.95 | 87% | 86.9% | Matches |
| Borrowed time against own log, sites | 3.1 times | 2.8 times | Inside the paper's interval, 2.0 to 4.3 |
| Borrowed time, constructed / sites | 1.48 / 1.71 ms | 1.64 / 1.56 ms | Close. A few slow tenants move this average |
| Forced generic plan: recall and p95, smallest tenants | 0.70, 100 ms | 0.702, 100.5 ms | Matches |
| Partial indexes under a generic plan, p95 | 1.3 to 280 ms | 1.32 to 280.2 ms | Matches |
| Half precision, 1-10% tenants | 168 against 201 ms | 168.3 against 200.5 ms | Matches |
| Section IV: recall, nDCG and served shares | several | recalculated in the 25 December review | Matches |
| Load test, 2,834 against 5,183 queries per second | same | read in the result file only | Not recalculated |

### Can you say "nothing is false or assumed"?

**Do not claim that in absolute words.** You can truthfully say: *"All reported numbers come from recorded experiments, and the main results were recalculated from the raw data."*

| Item | Status |
|---|---|
| Experimental numbers | From recorded runs. I did not rerun the experiments, so an error during a run itself could go unseen |
| Constructed tenants | Made by the authors from real public documents. The paper says this clearly |
| Why stored vectors mislead | An untested explanation. The paper says so |
| The five-step procedure | A suggestion, not a tested result. The paper says so |
| "At least 95% of constructed tenants" | The estimate is 97.3%, but the interval starts at 94%, so it is not proven. The Table IV note says so |
| Predictions made before the runs | The commit order supports this for the Stack Exchange runs. The history is your own, so outsiders cannot fully verify it |

## 6. Was anything copied?

### Ideas

| Part of the paper | Known before? | By whom |
|---|---|---|
| Tuning on stored vectors misleads when there is no query log | **Yes** | Loh and Lee, reference [3]. I checked the text: up to 99.6% of real queries missed the goal |
| Real queries repair most of that problem | **Yes** | Loh and Lee [3] |
| Partitions suit many tenants | **Yes** | pgvector documentation; Singhal [12] |
| Prepared statements can damage recall | **Yes** | The pgvector-tenant-recall repository [13] |
| Other tenants' queries as the replacement | **I found no earlier work** | Appears to be yours |
| Measuring their safety and cost on 89 real sites | **I found no earlier work** | Appears to be yours |

The known parts are cited, so this is normal research and not copying. My search was limited, so do not write "we are the first".

### Text and references

| Check | Result |
|---|---|
| Shared runs of seven words with Singhal, Loh and Lee, RCheck and one related tuning paper | None |
| Web search for some of the paper's distinctive phrases | No match found |
| The 20 references with a DOI or arXiv number | All 20 exist and match |
| The 6 web references (software, data, documentation) | Not all opened again in this review |

**This is not a formal plagiarism check.** Run Turnitin or iThenticate through your university before you submit.

### Was it developed by you?

The data, code and results are the project's own. The acknowledgment also says that an AI system wrote and ran the code, analysed the results and drafted the text. That disclosure is right and must stay. As authors you are responsible for all of it, so both of you must be able to explain every experiment without help. Check the venue's AI rules before submitting.

## 7. Problems to fix

| # | Priority | Problem | Fix |
|---|---|---|---|
| 1 | High | **A simple rival is missing.** As a quick test I took the setting chosen on stored vectors and raised it about three times. At 0.95 it reached 98.1% (constructed) and 96.7% (sites), in 1.41 and 0.64 ms. At 0.98 it reached 79.4% and 87.4%, clearly below borrowed queries | Add this comparison. I chose "three times" after seeing the data, so test it properly. It suggests that borrowed queries matter most at 0.98 |
| 2 | High | A fixed setting nearly equals the method, so the need for the method is unclear | State the message as "borrowed queries find a safe setting without a log", not "tune every tenant separately" |
| 3 | High | Only one model shows a large effect | Add at least one more model, preferably one not trained on Stack Exchange text |
| 4 | High | The recommended procedure is untested | Test it on the existing recall files, or call it a suggestion for future work |
| 5 | Medium | Calibration cost is missing | Measure the time to calibrate one tenant, including the exact searches |
| 6 | Medium | Some planned baselines were run but not mentioned. One setting from pooled own logs reached 86.1% and 91.0% at 0.95 | Add them to the paper or an appendix. They do not hurt your result |
| 7 | Medium | nomic was used without its recommended text prefixes | Repeat a small part with prefixes, or list it under limits. Now it appears only in the setup |
| 8 | Medium | The abstract calls 32% "close to" the default of 21% | Give both numbers |
| 9 | Medium | Code and data are only promised | Prepare an anonymous archive for the reviewers |
| 10 | Low | VADER, RoarGraph and Nomic Embed are cited as arXiv papers but now have published versions | Update these three references |
| 11 | Low | "Built" in Table III and "constructed" elsewhere mean the same | Use one word |

Problems 1, 4, 6, 8, 10 and 11 need no new database experiments. Problems 3, 5 and 7 do.

The anonymous PDF and Word file contain no author names in the places I checked. Your GitHub repository address does contain a name, so do not link it in a double-blind submission.

## 8. Can it be published?

| Venue type | My opinion |
|---|---|
| Top database venues (VLDB, SIGMOD) | Unlikely. Too little novelty, one laptop |
| IEEE COMPSAC 2027 and similar conferences | Realistic after problems 1 to 4 are fixed. Possible but risky now |
| Workshop or student track | Good chance after small fixes |
| Preprint (arXiv or Zenodo) | Ready after the plagiarism check and problems 8, 10 and 11. Check the conference's preprint rule first |

The COMPSAC 2027 website gives 31 January 2027 as the full-paper deadline. I could not confirm its page limit, double-blind rule or AI rule, so read the official call.

## 9. Final answers

| Your question | Answer |
|---|---|
| Is it a good topic and subject? | Yes, practical and current |
| Is it a good research paper? | Good in honesty and method, average in novelty |
| Are the experiments good? | Yes, with important comparisons missing |
| Is the data good? | Stack Exchange is good; the constructed tenants are average |
| Is there related work? | Yes, a lot. The closest paper is Loh and Lee [3] |
| Is it copied? | I found no copied text, and the known ideas are cited. A formal check is still needed |
| Does it contribute something? | Yes, one modest and useful finding |
| Are the results real? | The main results I recalculated match the raw data |
| Can it be published? | Yes, at a suitable venue and after revision. Acceptance is not certain |

**What I would do next:** fix problems 1, 2 and 4 first, because they need no new database runs and answer the hardest reviewer question. Then add a third model.

## 10. What I did not check

- I did not rerun any experiment or recalculate the load test.
- I read the code for the calibration experiments, not all of the project's code.
- I searched the full text of three related arXiv papers and Singhal's paper for the relevant parts. I did not read all 26 references in full. The authors should read [3], [12] and [17] completely.

Recalculation script: `docs/paper/review_check_2026-12-26.py`.
