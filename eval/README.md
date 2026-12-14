# ragbench: Week-2 baselines for the retrieval paper

Compares **dense (exact kNN)**, **BM25**, the app's **Postgres full-text** ranking, and **hybrid fusion**
(RRF and tuned convex combination) on BEIR datasets, with confidence intervals and paired significance tests.
It also measures the **nomic-embed-text prefix effect** (`plain` = what the app sends today vs `nomic_prefix`).

Dense search here is exact brute force on purpose: no ANN approximation error in the baselines.
pgvector/HNSW only matters later, in the tenant-filter study.

## One-time setup (Windows PowerShell)

```powershell
cd RAG-Model\eval
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Where results, datasets and embedding caches go (use your real Desktop path; it may be under OneDrive)
$env:RAG_EVAL_HOME = "$HOME\Desktop\RAG-Research"
# Postgres (only needed for --with-pg). Same server/db the app uses: localhost:5433 / rag_database
$env:PGPASSWORD = "<your postgres password>"

ollama pull nomic-embed-text
python -m ragbench.smoke          # every line should say [ OK ]
python -m pytest -q tests         # expect: 18 passed, 5 skipped (the skipped ones need Postgres)
```

To make the variables permanent use `setx RAG_EVAL_HOME "..."` and open a new terminal.
Optional: run the 5 Postgres tests too: `$env:BENCH_TEST_PG_DSN="postgresql://postgres@localhost:5433/rag_database"` then `pytest` again.

## Runs

1. **Quick check with the real Ollama (about 5 minutes). Smoke only, not a result:**
   ```powershell
   python -m ragbench.run_baselines --dataset scifact --subsample-docs 500 --limit-queries 30 --variants plain,nomic_prefix --with-pg
   ```
2. **Real run, SciFact** (5,183 docs; downloads the dataset the first time):
   ```powershell
   python -m ragbench.run_baselines --dataset scifact --variants plain,nomic_prefix --with-pg
   ```
3. **Real run, NFCorpus** (3,633 docs):
   ```powershell
   python -m ragbench.run_baselines --dataset nfcorpus --variants plain,nomic_prefix --with-pg
   ```

Embeddings are cached in shards, so you can stop (Ctrl+C) and re-run the same command to resume.
Close heavy apps first: memory was at about 80% in your screenshots.

## Where things are saved

`%RAG_EVAL_HOME%\results\<dataset>\<timestamp>\` contains `summary.md` (the table), `summary.csv`,
`comparisons.csv` (paired tests, Holm-corrected), `per_query.csv`, `runs_top100.json`, and `manifest.json`
(git commit, package versions, GPU, Ollama version and model digests, timings, tuned alpha).
Datasets are in `...\datasets`, embeddings in `...\cache`.

## Sanity numbers

From the BEIR paper (approximate), a correct BM25 should land near nDCG@10 0.67 on SciFact and 0.32 on NFCorpus.
If yours is far from that, data loading is wrong: send me `manifest.json` and `summary.md`.

## Notes

* `--with-pg` creates schema `bench` in `rag_database` (separate from the app's tables). Remove with `DROP SCHEMA bench CASCADE;`.
* Convex fusion's alpha is tuned on the `train` split and reported on `test` (no tuning on test).
* `--subsample-docs` / `--limit-queries` runs are flagged `smoke_only`; never quote them.
* Cross-encoder reranking is not in this version.
