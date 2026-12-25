# Independent strict review: Tenant Filtering in pgvector 1.0

Written 25 December 2026. I did not do the original work. I read the draft, the brief and the research log, recalculated the main numbers from the raw per-query files, looked at the three figures, read the main experiment and statistics code, and searched current literature. No results, code, paper text or database were changed.

## 1. Verdict

**Not publishable as it stands. Worth continuing, because I found no flaw that kills the project.**

As a reviewer today I would answer "major revision" at a journal that allows it. At IEEE Access, which only accepts or rejects, I would answer "reject, resubmission allowed".

- **The data are real and the headline numbers reproduce.** That is the hardest part to fix later, and it is in good shape.
- **The main weakness is novelty.** Much of the practical advice is already public.
- **The main error is an over-general recommendation.** "Partitions for every tenant" passes the paper's own test with the first embedding model and fails it with the second. The draft does not say so.
- **The realistic target is a journal or workshop that judges soundness more than novelty.** A top database or search conference is not realistic with this content.

### Ratings

| Item | Score / 10 | Short reason |
|---|---:|---|
| Topic | 7 | Practical and timely: pgvector 1.0 came out on 8 December 2026 |
| Problem statement | 7 | Clear question, but the paper around it is unfocused |
| Novelty | 4 | Close preprint and public benchmarks already cover much of it |
| Experiment design | 6 | Broad and careful, with important gaps |
| Data | 6 | Real text and human labels, but artificial tenants |
| Statistics | 7 | Better than most student papers; independence is overstated |
| Results: correctness | 8 | Main numbers reproduced from raw files |
| Results: importance | 5 | Useful, mostly confirms known advice |
| Graphs | 5 | Readable, but one is misleading and all need work |
| Writing | 5 | Honest and clear in places, still a working draft |
| Openness and record keeping | 9 | Excellent log; failures and withdrawn results are kept |
| **Overall today** | **5** | **Major revision** |

These scores are my judgement, not a formula.

## 2. Topic and problem statement

**Topic.** Many companies store all customers' ("tenants'") documents in one PostgreSQL table. Each search must return only one customer's documents. The pgvector extension speeds up search with HNSW, an approximate index that is fast but can miss some correct results. The paper asks how much is missed, and how slow each option is, for small and large tenants.

**Problem statement.** The question in Section 3.1 is good: specific, measurable and useful. The paper weakens it by adding hybrid search, rerankers, re-embedding cost and outdated document versions. A reviewer will ask why these are in the same paper.

**Fix:** make tenant filtering the whole paper. Cut Section 5 to an appendix or remove it.

## 3. Do the numbers hold up?

I recalculated these from `per_query.csv` in the run folders.

| Claim in the draft | My recalculation | Result |
|---|---|---|
| Smallest tenants, forced 1.0 default: recall 0.63 (nomic), 0.56 (arctic) | 0.631, 0.558 | Matches |
| Tenants of 0.1-1%: 0.84, 0.72 | 0.842, 0.721 | Matches |
| 11 to 31 times exact's median latency | 11.5 and 30.7 | Matches |
| Planner uses the shared index for a quarter to half of 0.1-1% queries | 24.9% and 44.7% | Matches |
| nDCG loss 0.020 and 0.067 | 0.020 and 0.067 | Matches |
| Partition recall below 10% of corpus: at least 0.98 (nomic), 0.92 (arctic) | 0.984, 0.923 | Matches |
| Held-out test at 50 ms: planner 79% / 86%, partitions 97.5% / 98% | Same | Matches |

*Recall* means the share of the true top 10 that was found. *nDCG* scores how good the ranking is, using human relevance labels. *p95* is the time that 95% of queries stay under.

I read the load-test and baseline (BEIR) output but did not recalculate it from raw files.

**So the numbers are not the problem. Some of the conclusions drawn from them are.**

## 4. Serious problems, in order

### Problem 1. The best recommendation fails with the second model (must fix)

The held-out test counts a tenant as "served" if recall is at least 0.98 and p95 is at most 50 ms. It was run with nomic only. I applied the same rule to the existing arctic runs:

| Policy | nomic, 4 main runs | arctic, 4 main runs |
|---|---:|---:|
| Partitions for every tenant | 96.5-97.5% | **67.0-78.5%** |
| Planner default | 81.5-86.0% | 69.5-79.5% |
| Half-precision exact scan for every tenant | 96.5-97.5% (supplementary runs) | 97.0-97.5% |

With arctic, partitions are no better than the planner default on this test. Among arctic tenants with 1,000 or more documents, where the partition has an HNSW index, only 51% reach 0.98 recall.

The result also depends on the 0.98 cut-off. At 0.95, arctic partitions serve 80.5-86.5%; at 0.90, 98-99%. Partitions are still much better on average recall (0.92 against 0.79 for medium tenants).

The abstract and conclusion present the 94-100% result without saying it is for one model. This must change.

**Fix:** report the test for both models and several recall cut-offs. State the recommendation as "partition, then check recall and raise ef_search or build a denser index". This could become the paper's most interesting finding: *partitioning fixes the filter problem but not the index-quality problem.*

### Problem 2. Novelty is thin (the most likely reason for rejection)

| Source | What it already shows |
|---|---|
| [Singhal, November 2026](https://doi.org/10.5281/zenodo.24286318) | Post-filtering, iterative scan, partitions and half-precision scan in pgvector 0.8; gives the "exact, half precision, partition" ladder. Also reports half precision as 3.4-5.4 times faster, close to this paper's 3-6 times |
| [pgvector-tenant-recall](https://github.com/atokim4/pgvector-tenant-recall) (created November 2026) | Recall **per tenant size**, 2,115 tenants, real Wikipedia text as well as synthetic data, planner choice, prepared statements, row-level security |
| [pgvector-filtered-recall](https://github.com/OmkarPalika/pgvector-filtered-recall) | Shows that the memory limit and tuple limit must be raised **together**, which is this project's E36 finding, plus concurrency and clustered tenants |
| [Amanbayev et al. 2026](https://arxiv.org/abs/2602.11443) | The planner often picks an approximate plan when an exact one would do |
| pgvector documentation | Already recommends partitioning for many tenants |

The two GitHub projects are not in the draft or the reference list. They are not peer reviewed, but a reviewer can find them in one search. The draft's claim that no earlier work uses real text with relevance labels, many skewed tenants or 1.0 defaults is still true for the papers it names, and I found no earlier work with **nDCG by tenant size**. But "real text" and "tenant size" alone are no longer new.

What still looks new, from my search:

1. Ranking quality (nDCG) next to recall, by tenant size, for two models.
2. pgvector 1.0's new default measured on a realistic size mix.
3. Partitions' success depending on the embedding model.
4. A held-out test in which a fitted rule does **not** beat a simple fixed rule.
5. Partial indexes giving about half the throughput of partitions at 16 clients.

**Fix:** rewrite the contributions around these five, cite the two repositories, and call the rest replication. Also explain why Singhal finds 0.17 recall for strict mode at 1% share while this study finds about 0.84 for 0.1-1% tenants. A reviewer will notice.

### Problem 3. The recall-versus-ranking comparison mixes two query sets (must fix)

The abstract compares a recall loss of 0.37 with an nDCG loss of 0.020. Recall is averaged over all queries, including "probe" queries borrowed from other tenants. nDCG uses only the tenant's own queries. On the **same** queries:

| Group | Recall loss, as reported | Recall loss, same queries as nDCG | nDCG loss |
|---|---:|---:|---:|
| Smallest, nomic | 0.369 | **0.252** | 0.020 |
| Smallest, arctic | 0.442 | **0.334** | 0.067 |
| 0.1-1%, nomic | 0.158 | **0.118** | 0.021 |
| 0.1-1%, arctic | 0.279 | **0.251** | 0.084 |

The conclusion survives, but the gap is smaller than stated. Two more limits apply:

- The smallest group has only 592 own-query rows from 399 different queries. nDCG changed for about 7% of those rows with nomic, so roughly 40 cases carry that result.
- Exact search already scores 0.965 there. Random slices of mixed collections make the right document easy to find, so there is little room to lose quality.

**Fix:** use the matched numbers in the abstract and tables. Keep the ceiling warning next to the claim.

### Problem 4. The planner result may not match real applications (must test)

The harness switches prepared statements off, so PostgreSQL makes a fresh plan for each tenant. The code comment says this matters, but **the draft never mentions it**. Many applications do the opposite: the PostgreSQL Java driver [switches to server-side prepared statements after 5 uses by default](https://jdbc.postgresql.org/documentation/server-prepare). PostgreSQL may then use one general plan for all tenants. This project's own application uses Java's JdbcTemplate.

The GitHub benchmark above found that this changes the results sharply, in either direction depending on the indexes. "The planner protects the smallest tenants" is therefore only shown for fresh plans.

**Fix:** run the planner strategy again with a forced general plan and with automatic choice. If it is not run, state the limit in the abstract, not only in the threats section.

### Problem 5. "Held-out" is only partly true (must reword)

The two held-out runs use new tenant splits, but **every one of their queries (3,716 and 2,716) was already used in the main runs**, as were the documents. The rule was fitted on those main runs. This tests new tenant layouts, not new queries or data.

**Fix:** call it "held-out tenant splits". Better, add one new collection.

### Problem 6. An unfavourable number is missing from the draft (must fix)

The project's own file reports success weighted by queries as well as by tenants. The draft gives only the tenant version:

| Policy at 50 ms | By tenant (in draft) | By query (not in draft) |
|---|---:|---:|
| Fitted rule | 94.0% / 99.0% | 61.6% / 91.8% |
| Partitions for all | 97.5% / 98.0% | 73.1% / 85.7% |
| Planner default | 79.0% / 86.0% | 39.0% / 51.4% |

Large tenants fail more often and hold many of the queries. E23 promised to report these shares. Leaving them out looks selective, even if it was accidental.

### Problem 7. The exact-scan baseline changes between runs (must check)

For medium tenants, exact search has a p95 of 245 ms in the main runs and 482 ms in the runs that added the half-precision column. The queries and seeds are the same. The draft shows both numbers without explaining the gap.

A likely cause, which I have not tested, is that adding and filling the new column makes the table larger on disk, so the baseline gets slower. Against the faster baseline, the half-precision p95 gain for medium tenants is about 1.7 times, not 3.3 times. For the smallest tenants the gain stays near 3 times. This cross-run comparison was on different days, so treat it as a warning, not a corrected result.

**Fix:** measure exact and half precision on separately built, compact tables.

## 5. Experiments

| Part | Quality | Comment |
|---|---|---|
| Main tenant study (E11) | Good | Four runs, exact truth checked separately, plan recorded for every query |
| Second model (E16) | Good and essential | Shows that the harm varies by model. Its message is underused |
| Held-out rule (E23-E29) | Useful but limited | An honest negative result; one model, reused queries |
| Load test (E30-E33) | Fair | A real flaw was found, withdrawn and rerun. Smaller table, light inserts only |
| Index settings, tuned memory (E24, E36) | Fair | One seed each, exploratory |
| Search baselines, rerankers | Correct but off topic | Matches published BEIR values |
| Outdated versions (lifecycle) | Weak | Score ceiling, leaked wording, no human check. Remove from this paper |
| Re-embedding | Off topic | Already left out of the draft; keep it out |

Smaller design points a strict reviewer will raise:

- Each query is run once just before it is timed, so the timings are best-case, fully warmed-up values. The draft mentions a warm-up but not this.
- Strategies always ran in the same order in the main study. E30 suspected that order affected its results; the main study should at least discuss it.
- Everything ran on one laptop, inside Docker on Windows. Relative order is more believable than exact milliseconds.
- 200 tenants is small for a multi-tenant service. Thousands of partitions may behave differently.
- nomic was used without its recommended text prefixes. The reason is given, but expect the question.

## 6. Data

**Strengths:** 795,048 real documents, seven public collections, human relevance labels, two embedding models, and per-query results kept.

**Weaknesses:**

- **The tenants are invented.** They are close to random slices of mixed topics. Real customers have their own topics and vocabulary. The check with topic-based tenants has only 7 tenants and mixed results.
- **One collection dominates.** Quora is 66% of the documents, and its texts are short questions, not document passages.
- **The smallest groups lack variety.** No NFCorpus or TREC-COVID own queries fall in the smallest group.
- **Relevance labels are incomplete.** nDCG can miss harm when a lost document was relevant but never labelled.

These are acceptable if stated clearly. Adding a dataset with natural owners would raise the paper's level more than any other data change.

## 7. Statistics

**Good:** paired comparisons, confidence intervals grouped by tenant, correction for 168 tests, a minimum size for a difference to matter, and failed hypotheses reported as failed.

**Needs work:**

- **Runs are treated as independent, but all four reuse the same 3,716 queries.** I regrouped by query as a check. The nDCG loss for the smallest tenants stays below zero: interval -0.034 to -0.008, against -0.031 to -0.011 in the draft. The main conclusion holds. Report this check.
- **Per-tenant p95 is weak.** In the held-out runs the median tenant has 14 queries and 79% have 20 or fewer. With so few, p95 is almost the slowest query. Show uncertainty or require more queries.
- **The largest group cannot be tested.** It has six run-tenant pairs. The draft admits this.
- **"Pre-registered" needs a clearer meaning.** Plans were saved in the project's own git history, not a public registry. Say "recorded in the repository before the run".

## 8. Graphs

| Figure | Verdict | What to change |
|---|---|---|
| 1. Recall by tenant size | Useful; best candidate for the main figure | Legend covers data. Add error bars and partial indexes. It averages by tenant while Table 3 averages by query (planner, 0.1-1%: 0.986 against 0.973), so use one method |
| 2. Latency by tenant size | Informative | Legend overlaps points; colours are crowded. Only nomic and one run. Explain why the planner's points split into two bands |
| 3. Tenants served | **Misleading** | Bars start at 70%, which exaggerates differences, and the legend covers bars. Start at 0 or use dots. Add arctic and the query-weighted result |

Missing figures: recall against latency for each strategy, recall loss against nDCG loss on matched queries, and throughput against number of clients.

## 9. Errors inside the draft

- **Section 6 contradicts Section 4.1.** Section 6 says memory is the binding limit of the iterative scan. Section 4.1 and E36 show that memory and the tuple limit must both be raised.
- **"Structural" is too strong.** The abstract says the smallest tenants' loss is structural, yet raising both limits lifts recall from 0.63 to 0.91. Say "not fixed by a denser index".
- **AI use is not disclosed.** The log shows AI assistance, and the draft has no statement. IEEE Access [requires AI-generated text to be disclosed](https://ieeeaccess.ieee.org/authors/submission-guidelines/) in the acknowledgements. Agree the wording with your supervisor.
- **Several references were read only as abstracts or summaries.** Read every paper you make a claim about.
- **Working notes remain:** experiment codes, TODOs, a working title and a missing code licence.

## 10. Fatal, fixable or acceptable?

| Issue | Type | Action |
|---|---|---|
| Thin novelty | Fatal for top venues; fixable elsewhere | Reframe around the five points in Problem 2 |
| Partition advice fails with arctic | Fatal if left; fixable | Report both models and change the conclusion |
| Mixed query sets in the headline | Fixable, no new run | Use matched numbers |
| Missing query-weighted results | Fixable, no new run | Add to table and text |
| "Held-out" wording | Fixable, no new run | Reword; new data is better |
| Contradictions, Figure 3, AI statement | Fixable, no new run | Edit |
| Prepared statements not tested | Fixable | One new experiment |
| Exact baseline shift | Fixable | One new experiment |
| Mixed topics in the paper | Fixable | Remove Section 5 |
| Artificial tenants | Acceptable limitation | State early; natural owners would be better |
| One laptop, 200 tenants | Acceptable at modest venues | State; a second machine would help |
| Few large tenants, incomplete labels | Acceptable limitation | State |

## 11. Where could it be published?

| Venue type | Realistic? | Why |
|---|---|---|
| VLDB, SIGMOD, ICDE, SIGIR full papers | No | Needs deeper insight, larger scale and stronger novelty. VLDB does have an [experiments and benchmarks category](https://vldb.org/2027/call-for-research-track.html), so the topic fits, but this study does not reach that level |
| Information Processing & Management, IEEE TKDE | No | Contribution too narrow |
| PeerJ Computer Science | Best journal fit after fixes | Its [scope page](https://peerj.com/about/aims-and-scope/cs) says it judges soundness, not novelty or impact |
| IEEE Access | Possible after fixes, risky | Accept-or-reject decision, [about 20% acceptance](https://ieeeaccess.ieee.org/about/), fee of $2,160. It does not demand high novelty but wants work distinct from earlier publications |
| Database testing or benchmarking workshop | Good fit after fixes | A focused, shorter version suits this. I did not verify 2027 deadlines |
| Smaller peer-reviewed conference | Realistic after fixes | Check indexing and reputation with your supervisor |
| arXiv or Zenodo preprint | Yes, after the no-run fixes | Gives a public date, but is not peer review |

I read PeerJ's criteria through search results because its site blocked direct access. Check its current rules and fees yourself. Avoid any journal that promises quick acceptance for a fee.

## 12. What to do next

**First, with no new experiments:**

1. Correct the partition conclusion using both models.
2. Replace the headline comparison with matched queries.
3. Add the query-weighted results and reword "held-out".
4. Cite the two GitHub benchmarks and rewrite the contributions.
5. Remove Section 5, fix the contradictions and redraw the figures.

**Then two short experiments:**

6. Planner choice with prepared statements.
7. Exact against half precision on separately built tables.

**If you want a stronger paper, choose one:** a dataset with natural owners, or 1,000 or more tenants.

A comparable recent run, E36, took about 3 hours on the laptop. That is a guide to machine time per run, not a promise for these designs.

**When to stop:** if the prepared-statement run removes the planner finding, and the corrected paper has little beyond Singhal and the public benchmarks, publish it as a preprint or workshop paper and do not spend months on a journal version.

## 13. Final answer

Yes, keep investing, but in **correcting and narrowing** this paper, not in adding more side studies. The experiments are honest and mostly sound. The results are good, not outstanding. After the fixes it is a credible submission to a soundness-focused journal or a workshop. Acceptance cannot be promised, and thin novelty will remain the biggest risk.
