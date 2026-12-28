"""Corrections asked for by docs/paper/independent_review_2026-12-25.md that need no new run.

    python -m ragbench.review_fixes     -> results/c3_analysis/review_fixes.md

1. recall loss and nDCG loss on the SAME own-tenant queries, with CIs clustered by tenant and by query
2. tenants served (tenant- and query-weighted) for BOTH embedders at several recall cut-offs
"""
import numpy as np
import pandas as pd

from .c3_own import BUCKETS, RUNS
from .decision_rule import E15, ROOT

COLS = ["strategy", "kind", "qid", "tenant", "tenant_size", "bucket", "recall@10", "ndcg@10", "latency_ms"]
ARCTIC = RUNS["arctic (E16)"]


def load(runs, strategies):
    d = pd.concat([pd.read_csv(ROOT / r / "per_query.csv", usecols=COLS).assign(run=r) for r in runs])
    return d[d.strategy.isin(strategies)]


def ci(values, cluster, rng, n=2000):
    """Cluster bootstrap CI of the query-weighted mean."""
    g = pd.DataFrame({"v": np.asarray(values), "c": np.asarray(cluster)}).groupby("c").v.agg(["sum", "count"]).to_numpy(float)
    i = rng.integers(0, len(g), (n, len(g)))
    b = g[i, 0].sum(1) / g[i, 1].sum(1)
    return f"[{np.percentile(b, 2.5):+.3f}, {np.percentile(b, 97.5):+.3f}]"


def matched(rng):
    L = ["## 1. Losses against exact on the same own-tenant queries", "",
         "| model | strategy | group | rows | distinct queries | recall loss, all queries | recall diff, own [CI by tenant] | nDCG diff, own [CI by tenant] | nDCG [CI by query] |",
         "|---|---|---|---|---|---|---|---|---|"]
    strat = ["hnsw_strict_ef40", "planner_default", "partition_default"]
    for model, runs in RUNS.items():
        d = load(runs, strat + ["exact"])
        key = ["run", "kind", "qid", "tenant"]
        ex = d[d.strategy == "exact"].set_index(key)[["recall@10", "ndcg@10"]].add_suffix("_ex")
        for s in strat:
            j = d[d.strategy == s].drop_duplicates(key).join(ex[~ex.index.duplicated()], on=key)
            for b in BUCKETS:
                a = j[j.bucket == b]
                o = a[a.kind == "own"]
                if o.empty:
                    continue
                dr, dn = o["recall@10"] - o["recall@10_ex"], o["ndcg@10"] - o["ndcg@10_ex"]
                cl = o.run + "/" + o.tenant.astype(str)
                L.append(f"| {model} | {s} | {b} | {len(o)} | {o.qid.nunique()} | {(a['recall@10'] - a['recall@10_ex']).mean():+.3f} | "
                         f"{dr.mean():+.3f} {ci(dr, cl, rng)} | {dn.mean():+.3f} {ci(dn, cl, rng)} | {ci(dn, o.qid, rng)} |")
    return L


def served():
    L = ["", "## 2. Tenants served: mean recall@10 >= cut-off and p95 <= 50 ms (min-max over 4 runs)", "",
         "| model | strategy | cut-off | by tenant | by query |", "|---|---|---|---|---|"]
    for model, runs in (("nomic", RUNS["nomic (E11)"]), ("nomic supplementary (E15)", E15), ("arctic", ARCTIC)):
        d = load(runs, ["partition_default", "planner_default", "x_exact_halfvec"])
        g = d.groupby(["strategy", "run", "tenant"]).agg(r=("recall@10", "mean"), p=("latency_ms", lambda v: np.percentile(v, 95)),
                                                         n=("qid", "nunique")).reset_index()
        for s in g.strategy.unique():
            for c in (0.90, 0.95, 0.98):
                x = g[g.strategy == s].assign(ok=lambda z: (z.r >= c - 1e-9) & (z.p <= 50))
                t = [v.ok.mean() for _, v in x.groupby("run")]
                q = [(v.ok * v.n).sum() / v.n.sum() for _, v in x.groupby("run")]
                L.append(f"| {model} | {s} | {c:.2f} | {min(t):.1%}-{max(t):.1%} | {min(q):.1%}-{max(q):.1%} |")
    return L


if __name__ == "__main__":
    md = "\n".join(["# Corrections from the independent review (no new runs)", ""] + matched(np.random.default_rng(0)) + served())
    (ROOT.parent / "c3_analysis" / "review_fixes.md").write_text(md, encoding="utf-8")
    print(md)
