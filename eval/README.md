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

# Results, datasets, and embedding caches default to eval\RAG-Research.
# Override only if you want to use another location:
# $env:RAG_EVAL_HOME = "C:\path\to\RAG-Research"
# Postgres (only needed for --with-pg). Same server/db the app uses: localhost:5433 / rag_database
$env:PGPASSWORD = "<your postgres password>"

ollama pull nomic-embed-text
python -m ragbench.smoke          # every line should say [ OK ]
python -m pytest -q tests         # expect: 18 passed, 5 skipped (the skipped ones need Postgres)
```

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
The local `eval\RAG-Research` data directory is git-ignored.

## Sanity numbers

From the BEIR paper (approximate), a correct BM25 should land near nDCG@10 0.67 on SciFact and 0.32 on NFCorpus.
If yours is far from that, data loading is wrong: send me `manifest.json` and `summary.md`.

## Notes

* `--with-pg` creates schema `bench` in `rag_database` (separate from the app's tables). Remove with `DROP SCHEMA bench CASCADE;`.
* Convex fusion's alpha is tuned on the `train` split and reported on `test` (no tuning on test).
* `--subsample-docs` / `--limit-queries` runs are flagged `smoke_only`; never quote them.

## Week 3: explain the PostgreSQL gap, headroom, reranker, more datasets

Embeddings are cached, so re-running a dataset with `--variants plain` reuses them (minutes, not hours).
Use your own timestamp folders; `<ts>` is the folder name under `results\<dataset>\`.

1. **Headroom of adaptive fusion** (no recompute; uses the `per_query.csv` you already have):
   ```powershell
   python -m ragbench.oracle "$env:RAG_EVAL_HOME\results\scifact\<ts>"
   python -m ragbench.oracle "$env:RAG_EVAL_HOME\results\nfcorpus\<ts>"
   ```
   Writes `oracle.md` next to the results.
2. **Why is PostgreSQL ranking weak?** Tries `ts_rank`, and normalisation flags 1/2/32, plus BM25 without stemming:
   ```powershell
   python -m ragbench.run_baselines --dataset scifact  --variants plain --with-pg --pg-ablation --bm25-nostem
   python -m ragbench.run_baselines --dataset nfcorpus --variants plain --with-pg --pg-ablation --bm25-nostem
   ```
3. **Cross-encoder reranker** (reranks the top 50 of RRF dense+BM25). It needs `pip install sentence-transformers`, and a CUDA build of torch to use the GPU
   (get the exact command from pytorch.org; check with `python -c "import torch; print(torch.cuda.is_available())"`):
   ```powershell
   python -m ragbench.run_baselines --dataset scifact --variants plain --rerank cross-encoder/ms-marco-MiniLM-L-6-v2 --rerank-depth 50
   ```
4. **More datasets** (these have only a `test` split, so fusion alpha stays 0.5, untuned; that is reported):
   ```powershell
   python -m ragbench.run_baselines --dataset arguana --variants plain --with-pg   # about 8.7k docs, ~13 min to embed
   python -m ragbench.run_baselines --dataset scidocs --variants plain --with-pg   # about 25.7k docs, ~39 min
   ```
   Time estimates assume your measured 11 docs/s. If Ollama is on the CPU that is the reason; fix that first (see `ragbench.smoke`).

## Week 4: hybrid with the improved PostgreSQL leg, cross-validated alpha, lifecycle benchmark

New runs in `run_baselines` (no flags needed beyond `--with-pg`): `pg_rank` (OR query, `ts_rank`, norm 1), `rrf_pgrank_<v>`
(dense + that leg), and `convex_cv_bm25_<v>` (5-fold, out-of-fold alpha; `--cv-folds 0` disables). Use the CV row, not the
untuned 0.5 row, for datasets without a train split (ArguAna, SCIDOCS).

Lifecycle benchmark (the paper's main contribution; see `ragbench/lifecycle/`):

```powershell
$env:LIFECYCLE_CONTACT = "you@example.com"      # goes into the Wikimedia User-Agent
python -m ragbench.lifecycle.build_lifecycle --articles ragbench\lifecycle\articles_example.txt --start 2022-01-01 --end 2026-11-30 --snapshots 8
python -m ragbench.lifecycle.run_lifecycle --dataset lifecycle-v0 --variants plain
```

The `$env:` assignment applies only to that PowerShell process. For future VS Code processes on Windows, set a persistent user variable locally with `[Environment]::SetEnvironmentVariable('LIFECYCLE_CONTACT', 'you@example.com', 'User')`, replacing the example with your email, then restart VS Code. Do not commit a real contact address.

Wikipedia text is CC BY-SA 4.0; `SOURCES.json` records title + revision ids for attribution. Queries from the built-in
heuristic are *cloze style* (changed value masked); report that limitation, or pass a `query_fn` backed by an LLM for natural questions.
