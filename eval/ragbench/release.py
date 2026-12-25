"""Stage a local release folder for the paper (code, small data, per-query results). Publishes nothing.

    python -m ragbench.release --out ../release-staging

What goes in:
- code: eval/ragbench, eval/tests, requirements (plus a lock file from the running venv)
- docs: README_RELEASE.md (written here), DATA_AND_LICENCES.md, the research log (pre-registrations and decisions)
- data: lifecycle-v0 and lifecycle-v1 (Wikipedia text, CC BY-SA 4.0, with SOURCES.json revision ids)
- results: manifests, summaries and per-query CSVs of every reported run; analysis tables
What stays out: BEIR corpora (fetched by the code), embedding caches, the application code, .env files,
docker-compose.yaml, logs. The staged tree is then scanned for secrets, e-mail addresses and local paths.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

from . import config

ROOT = Path(__file__).resolve().parents[2]          # repository root
EVAL = ROOT / "eval"
RESULT_FILES = {"manifest.json", "summary.md", "summary.csv", "per_query.csv", "comparisons.csv",
                "reference_unfiltered.csv", "cost.csv", "quality_per_query.csv", "report.md",
                "load_stats.md", "e31_stats.md", "e32_stats.md", "decision_rule.md", "rerank_stats.md"}
SKIP_DIRS = {"__pycache__", ".pytest_cache", "c3_smoke"}
SCAN = [("secret-like assignment", re.compile(r"(?i)(password|passwd|secret|api[_-]?key|token)\s*[:=]\s*['\"]?[A-Za-z0-9/+_\-]{8,}")),
        ("JWT", re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}")),
        ("e-mail address", re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[a-z]{2,}")),
        ("Windows user path", re.compile(r"(?i)C:\\\\?Users\\\\?[^\\\\\"]+")),
        ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"))]
ALLOWED_EMAIL = re.compile(r"(?i)noreply@anthropic\.com|avanish\.23mim10017@vitbhopal\.ac\.in|pc\.mim@vitbhopal\.ac\.in")  # author contact emails in the paper are intended


def copy_tree(src: Path, dst: Path, keep=lambda p: True):
    for p in src.rglob("*"):
        if any(part in SKIP_DIRS for part in p.parts) or not p.is_file() or not keep(p):
            continue
        t = dst / p.relative_to(src)
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, t)


def scan(root: Path) -> list[str]:
    hits = []
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix.lower() in {".npy", ".npz", ".xlsx"} or p.stat().st_size > 200_000_000:
            continue
        try:
            if p.suffix.lower() == ".gz":       # scan the decompressed text, not the compressed bytes
                import gzip
                text = gzip.decompress(p.read_bytes()).decode("utf-8", errors="ignore")
            else:
                text = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for name, rx in SCAN:
            for m in rx.finditer(text):
                if name == "e-mail address" and ALLOWED_EMAIL.fullmatch(m.group(0)):
                    continue
                if name == "e-mail address" and p.parts[-3:-1] and "datasets" in p.parts:
                    continue          # addresses inside public dataset text are left as published
                hits.append(f"{p.relative_to(root)}: {name}: {m.group(0)[:60]}")
                break
    return hits


def scrub_paths(root: Path):
    """Replace the local home path in manifests and reports with a placeholder."""
    home = str(config.home())
    variants = {home, home.replace("\\", "/"), home.replace("\\", "\\\\"), str(ROOT), str(ROOT).replace("\\", "\\\\")}
    for p in root.rglob("*"):
        if p.is_file() and p.suffix in {".json", ".md", ".csv", ".txt"}:
            t = p.read_text(encoding="utf-8", errors="ignore")
            u = t
            for v in sorted(variants, key=len, reverse=True):
                u = u.replace(v, "<RAG_EVAL_HOME>" if "RAG-Research" in v else "<REPO>")
            if u != t:
                p.write_text(u, encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "release-staging"))
    a = ap.parse_args(argv)
    out = Path(a.out).resolve()
    if out.exists():
        # OneDrive may mark synced folders read-only; clear the flag and retry.
        def _clear_ro(func, path, _exc):
            import os, stat
            os.chmod(path, stat.S_IWRITE)
            func(path)
        shutil.rmtree(out, onexc=_clear_ro)
    out.mkdir(parents=True)
    copy_tree(EVAL / "ragbench", out / "ragbench")
    copy_tree(EVAL / "tests", out / "tests")
    shutil.copy2(EVAL / "requirements.txt", out / "requirements.txt")
    lock = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True).stdout
    (out / "requirements-lock.txt").write_text(lock, encoding="utf-8")
    (out / "docs").mkdir()
    shutil.copy2(ROOT / "docs" / "research_log.md", out / "docs" / "research_log.md")
    home = config.home()
    for name in ("lifecycle-v0", "lifecycle-v1"):
        src = home / "datasets" / name
        if src.exists():
            copy_tree(src, out / "data" / name, keep=lambda p: p.suffix != ".xlsx" and "handcheck" not in p.parts)
    copy_tree(home / "results", out / "results", keep=lambda p: p.name in RESULT_FILES or p.parent.name.endswith("_analysis")
              or ("c3_load" in p.parts and p.name.endswith(".csv.gz") and "smoke" not in p.parent.name)
              or "analysis" in p.parts)
    (out / "README_RELEASE.md").write_text(README, encoding="utf-8")
    (out / "DATA_AND_LICENCES.md").write_text(DATA, encoding="utf-8")
    scrub_paths(out)
    hits = scan(out)
    (out / "SCAN_REPORT.txt").write_text("\n".join(hits) or "no findings", encoding="utf-8")
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"staged {out} ({size / 1e6:.0f} MB); scan findings: {len(hits)}")
    for h in hits[:40]:
        print("  " + h)


README = """# Tenant filtering in pgvector 1.0: code, data and results

Release staging for the paper (draft). Not yet published. Authors: Avanish Pratap Singh and S. Devaraju (VIT Bhopal University). Archive: Zenodo (planned). Code licence: not yet decided; none is granted until one is added.

## Contents
- `ragbench/`: the harness. Main entry points:
  - `python -m ragbench.c3 ...` one tenant-filter run (see `c3_pipeline.py` for every reported configuration)
  - `python -m ragbench.c3_stats` / `python -m ragbench.c3_robust` tables, CIs and tests
  - `python -m ragbench.run_baselines` / `python -m ragbench.beir_stats` BEIR baselines (K2, K3)
  - `python -m ragbench.reembed` re-embedding cost and quality (E20)
  - `python -m ragbench.rerank_stats` reranker check (E21)
  - `python -m ragbench.lifecycle.*` outdated-version study
- `tests/`: unit and known-answer tests (`pytest -q tests`; Postgres tests need `BENCH_TEST_PG_DSN`).
- `results/`: per-query CSVs, summaries and manifests (commit, package versions, model digests, Docker image
  digest, server settings) of every reported run, and the analysis tables.
- `data/`: the lifecycle collections (Wikipedia, CC BY-SA 4.0; revision ids in `SOURCES.json`).
- `docs/research_log.md`: pre-registrations, decisions and every result, in order, including negative ones.

## Reproduce
1. Python 3.13, `pip install -r requirements.txt` (exact versions: `requirements-lock.txt`).
2. Ollama with `nomic-embed-text` (digest 0a109f42...) and `snowflake-arctic-embed:33m` (digest e8db0186...).
3. PostgreSQL 17 with pgvector 1.0.0 (image `pgvector/pgvector:pg17`, digest in the manifests), shared_buffers 128MB,
   work_mem 4MB. Set the DSN with `--pg-dsn`.
4. BEIR collections are downloaded by the code on first use.
5. Run the stages in `ragbench/c3_pipeline.py` in order (tune, final, supp_nomic, final_arctic, index_quality,
   decision_heldout). Absolute latencies depend on hardware; compare strategies within a run.
"""

DATA = """# Data and licences

- BEIR collections (SciFact, NFCorpus, ArguAna, SCIDOCS, FiQA-2018, TREC-COVID, Quora) are not redistributed here;
  the code downloads them. Each keeps its own licence (see the BEIR repository).
- `data/lifecycle-*`: passages from Wikipedia article revisions, CC BY-SA 4.0. Attribution: the article titles and
  revision ids in `SOURCES.json`; text by Wikipedia contributors.
- `data/lifecycle-v1/candidates.jsonl`: questions and labels generated by a local LLM (qwen3:8b) and filtered
  automatically. Not validated by people (see research log E22).
- Results contain document and query ids and scores only, no personal data.
"""


if __name__ == "__main__":
    main()
