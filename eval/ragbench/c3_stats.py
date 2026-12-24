"""C3 analysis across final runs (pre-registered in docs/research_log.md E2/E7).

    python -m ragbench.c3_stats --queries report --out RAG-Research/results/c3_analysis

For every strategy (except exact) and size bucket, versus `exact` (and versus the 1.0 default `hnsw_strict_ef40`):
  recall@10 (own + probe queries) and nDCG@10 (own-tenant queries; bucket of the querying tenant)
  - mean difference with 95% CI: cluster bootstrap over (run, tenant)
  - p: paired cluster sign-flip permutation over (run, tenant); Holm over the whole pre-declared family
  - effect size d_z; "matters" flags: |recall diff| >= 0.01, |nDCG diff| >= 0.005
Latency: median ratio (strategy / exact) per bucket with cluster-bootstrap CI; |median diff| < 1 ms is "negligible".
Exploratory strategies (prefix x_) are reported but not in the Holm family. Per-run summaries are listed too.
The >=10% bucket has at most a handful of (run, tenant) clusters; its rows are kept in the family (conservative) but
labelled descriptive, since an exact sign-flip test cannot go below p = 2/2**k.

Filters (E12): --model, --tenant-mode (manifests without it are Zipf runs), --runs (explicit run names),
--refs (reference strategies), --cluster query (dataset-as-tenant runs: 7 tenants, query-level bootstrap, descriptive).
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from . import config, metrics

BUCKETS = ["<0.1%", "0.1-1%", "1-10%", ">=10%"]
N = 5000


def load_runs(root: Path, queries: str, model: str | None = None, tenant_mode: str | None = None,
              names: list[str] | None = None) -> list[tuple[str, dict, list[dict]]]:
    runs = []
    for man in sorted(root.glob("*/manifest.json")):
        m = json.loads(man.read_text(encoding="utf-8"))
        a = m.get("args", {})
        if names is not None:
            if man.parent.name not in names:
                continue
        elif a.get("queries") != queries or a.get("reuse_table"):
            continue
        if model and a.get("model") != model:
            continue
        if tenant_mode and (a.get("tenant_mode") or "zipf") != tenant_mode:
            continue
        rows = list(csv.DictReader(open(man.parent / "per_query.csv", encoding="utf-8")))
        runs.append((man.parent.name, a, rows))
    return runs


def paired(rows_by_run, strat_a, strat_b, metric, kinds, cluster="tenant"):
    """Aligned per-query values of two strategies. Returns (a, b, cluster ids, buckets)."""
    a, b, cl, bk = [], [], [], []
    for run, rows in rows_by_run.items():
        idx = defaultdict(dict)
        for r in rows:
            if r["kind"] in kinds and r.get(metric, "") != "":
                idx[r["strategy"]][(r["kind"], r["qid"], r["tenant"])] = r
        for key, ra in idx.get(strat_a, {}).items():
            rb = idx.get(strat_b, {}).get(key)
            if rb is None:
                continue
            a.append(float(ra[metric]))
            b.append(float(rb[metric]))
            cl.append(f"{run}/{ra['tenant']}" + (f"/{ra['kind']}/{ra['qid']}" if cluster == "query" else ""))
            bk.append(ra["bucket"])
    return np.array(a), np.array(b), np.array(cl), np.array(bk)


def cluster_boot(d: np.ndarray, cl: np.ndarray, stat=np.mean, n=N, seed=0):
    rng = np.random.default_rng(seed)
    ug, inv = np.unique(cl, return_inverse=True)
    groups = [np.where(inv == g)[0] for g in range(len(ug))]
    vals = []
    for _ in range(n):
        pick = rng.integers(0, len(groups), len(groups))
        vals.append(stat(d[np.concatenate([groups[i] for i in pick])]))
    return float(stat(d)), float(np.quantile(vals, .025)), float(np.quantile(vals, .975))


def signflip(d: np.ndarray, cl: np.ndarray, n=100_000, seed=0, chunk=10_000) -> float:
    """Cluster sign-flip permutation p-value. 100k flips so that Holm over ~170 tests is not limited by resolution
    (min p ~1e-5). With k clusters the smallest attainable p is 2 / 2**k: a bucket with very few tenants cannot
    reach significance, which is reported, not hidden."""
    rng = np.random.default_rng(seed)
    ug, inv = np.unique(cl, return_inverse=True)
    s = np.bincount(inv, weights=d)
    obs = abs(s.sum())
    if obs == 0:
        return 1.0
    hits, done = 0, 0
    while done < n:
        m = min(chunk, n - done)
        flips = rng.choice([-1.0, 1.0], size=(m, len(ug)))
        hits += int(np.sum(np.abs(flips @ s) >= obs - 1e-12))
        done += m
    return float(max((hits + 1) / (n + 1), 2.0 / 2 ** len(ug) if len(ug) < 60 else 0.0))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--queries", default="report")
    ap.add_argument("--out", default="")
    ap.add_argument("--boot", type=int, default=N)
    ap.add_argument("--model", default="")
    ap.add_argument("--tenant-mode", default="")
    ap.add_argument("--runs", default="", help="comma list of run folder names (overrides the queries filter)")
    ap.add_argument("--refs", default="exact,hnsw_strict_ef40")
    ap.add_argument("--cluster", choices=["tenant", "query"], default="tenant")
    a = ap.parse_args(argv)
    root = config.home() / "results" / "c3"
    runs = load_runs(root, a.queries, a.model or None, a.tenant_mode or None,
                     [x for x in a.runs.split(",") if x] or None)
    if not runs:
        raise SystemExit("no runs found")
    rows_by_run = {name: rows for name, _, rows in runs}
    strategies = list(dict.fromkeys(r["strategy"] for _, _, rows in runs for r in rows))
    refs = [r for r in a.refs.split(",") if r and r in strategies]
    out = [f"# C3 analysis ({a.queries} queries; {len(runs)} runs; model {a.model or 'any'}; "
           f"tenant mode {a.tenant_mode or 'any'}; clusters = {'(run, tenant)' if a.cluster == 'tenant' else 'query'})", "",
           "Runs: " + "; ".join(f"`{n}` seed {x['seed']} zipf {x['zipf']} tau {x['tau']}" for n, x, _ in runs), ""]

    # ---------------- family vs exact (and vs the 1.0 default) ----------------
    tests = []
    for ref in refs:
        for s in strategies:
            if s == ref or s == "exact":
                continue
            for metric, kinds in (("recall@10", ("own", "probe")), ("ndcg@10", ("own",))):
                av, bv, cl, bk = paired(rows_by_run, s, ref, metric, kinds, a.cluster)
                for b in BUCKETS:
                    m = bk == b
                    if m.sum() < 5:
                        continue
                    d = av[m] - bv[m]
                    mean, lo, hi = cluster_boot(d, cl[m], n=a.boot)
                    p = signflip(d, cl[m])
                    tests.append({"ref": ref, "strategy": s, "metric": metric, "bucket": b, "n": int(m.sum()),
                                  "clusters": len(set(cl[m])), "mean_s": float(av[m].mean()), "mean_ref": float(bv[m].mean()),
                                  "diff": mean, "lo": lo, "hi": hi, "p": p, "dz": metrics.cohens_d_paired(av[m], bv[m]),
                                  "exploratory": s.startswith("x_")})
    fam = [t for t in tests if not t["exploratory"]]
    for t, adj in zip(fam, metrics.holm([t["p"] for t in fam])):
        t["p_holm"] = adj
    thr = {"recall@10": 0.01, "ndcg@10": 0.005}
    for ref in refs:
        out += [f"## Quality vs `{ref}` (diff = strategy - {ref}; 95% CI by (run, tenant) cluster bootstrap; "
                f"Holm over {len(fam)} pre-declared tests)", "",
                "| strategy | metric | bucket | n | clusters | strategy | ref | diff [95% CI] | p Holm | d_z | matters? |",
                "|---|---|---|---|---|---|---|---|---|---|---|"]
        for t in tests:
            if t["ref"] != ref:
                continue
            ph = f"{t['p_holm']:.4f}" if "p_holm" in t else f"{t['p']:.4f} (expl.)"
            if t["bucket"] == ">=10%" or a.cluster == "query":
                ph += " (descr.)"
            matters = "yes" if abs(t["diff"]) >= thr[t["metric"]] else "no"
            out.append(f"| {t['strategy']} | {t['metric']} | {t['bucket']} | {t['n']} | {t['clusters']} | {t['mean_s']:.3f} | "
                       f"{t['mean_ref']:.3f} | {t['diff']:+.3f} [{t['lo']:+.3f}, {t['hi']:+.3f}] | {ph} | {t['dz']:.2f} | {matters} |")
        out.append("")

    # ---------------- latency ----------------
    out += ["## Latency (server planning + execution, median of reps; ratio of medians vs exact with 95% CI)", "",
            "| strategy | bucket | p50 ms | p95 ms | median ratio vs exact [95% CI] | under-filled | plans |",
            "|---|---|---|---|---|---|---|"]
    for s in strategies:
        for b in BUCKETS:
            sel = [(run, r) for run, rows in rows_by_run.items() for r in rows
                   if r["strategy"] == s and r["bucket"] == b and r["kind"] in ("own", "probe")]
            if not sel:
                continue
            ex = {(run, r["kind"], r["qid"], r["tenant"]): float(r["latency_ms"]) for run, rows in rows_by_run.items()
                  for r in rows if r["strategy"] == "exact" and r["bucket"] == b and r["kind"] in ("own", "probe")}
            lat = np.array([float(r["latency_ms"]) for _, r in sel])
            exl = np.array([ex.get((run, r["kind"], r["qid"], r["tenant"]), np.nan) for run, r in sel])
            cl = np.array([f"{run}/{r['tenant']}" + (f"/{r['kind']}/{r['qid']}" if a.cluster == "query" else "")
                           for run, r in sel])
            ok = ~np.isnan(exl)
            pair = np.stack([lat[ok], exl[ok]], 1)
            ratio = cluster_boot(np.arange(ok.sum()), cl[ok],
                                 stat=lambda idx: float(np.median(pair[idx.astype(int), 0]) / np.median(pair[idx.astype(int), 1])),
                                 n=min(a.boot, 2000))
            under = np.mean([int(r["returned"]) < min(10, int(r["tenant_size"])) for _, r in sel])
            pl = defaultdict(int)
            for _, r in sel:
                pl[r.get("plan", "")] += 1
            out.append(f"| {s} | {b} | {np.percentile(lat, 50):.2f} | {np.percentile(lat, 95):.2f} | "
                       f"{ratio[0]:.2f} [{ratio[1]:.2f}, {ratio[2]:.2f}] | {under:.3f} | "
                       f"{', '.join(f'{k} {v}' for k, v in sorted(pl.items()))} |")
    out.append("")
    out += ["## Per-run summaries", ""] + [f"- `{n}`: see `{n}/summary.md`" for n, _, _ in runs]
    text = "\n".join(out)
    dest = Path(a.out) if a.out else config.subdir("results", "c3_analysis", a.queries)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "analysis.md").write_text(text, encoding="utf-8")
    with open(dest / "tests.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(tests[0].keys()) + ["p_holm"], restval="")
        w.writeheader()
        w.writerows(tests)
    print(text[:4000])
    print(f"\nSaved to {dest}")


if __name__ == "__main__":
    main()
