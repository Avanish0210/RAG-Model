"""Own-tenant-only recall beside all-query recall (reviewer weakness W3).

Probe queries are held-out queries from other tenants' collections, issued against a tenant so that every
tenant is measured. This table restricts to each tenant's own queries. Tenants with no own query drop out.
Recall: mean per (run, tenant), then mean over (run, tenant); 95% CI by bootstrap over (run, tenant) clusters.
Paired difference own - all over the same clusters.

Usage: python -m ragbench.c3_own
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1] / "RAG-Research" / "results"
RUNS = {
    "nomic (E11)": ["20261222-093508", "20261222-155430", "20261222-203219", "20261223-010358"],
    "arctic (E16)": ["20261223-214133", "20261223-233918", "20261224-020715", "20261224-042424"],
}
STRATS = ["hnsw_off_ef40", "hnsw_strict_ef40", "planner_default", "partition_default", "partial_default", "x_exact_halfvec"]
BUCKETS = ["<0.1%", "0.1-1%", "1-10%", ">=10%"]


def boot(x, rng, n=4000):
    x = np.asarray(x)
    return np.percentile([x[rng.integers(0, len(x), len(x))].mean() for _ in range(n)], [2.5, 97.5])


def main():
    rng = np.random.default_rng(0)
    L = ["# Own-tenant-only recall@10 vs all queries (W3)", "",
         "Mean of per-tenant mean recall@10; 95% CI over (run, tenant) clusters. `own − all` is paired on tenants that have own queries.", ""]
    for model, runs in RUNS.items():
        df = pd.concat([pd.read_csv(ROOT / "c3" / r / "per_query.csv").assign(run=r) for r in runs])
        df = df[df.strategy.isin(STRATS)]
        L += [f"## {model}", "", "| strategy | group | tenants (with own) | own queries | all | own only | own − all [95% CI] |",
              "|---|---|---|---|---|---|---|"]
        for s in STRATS:
            d = df[df.strategy == s]
            if d.empty:
                continue
            for b in BUCKETS:
                x = d[d.bucket == b]
                allm = x.groupby(["run", "tenant"])["recall@10"].mean()
                own = x[x.kind == "own"].groupby(["run", "tenant"])["recall@10"].mean()
                if own.empty:
                    L.append(f"| {s} | {b} | {allm.size} (0) | 0 | {allm.mean():.3f} | — | — |"); continue
                diff = own - allm.loc[own.index]
                lo, hi = boot(diff.values, rng)
                L.append(f"| {s} | {b} | {allm.size} ({own.size}) | {int((x.kind == 'own').sum())} | {allm.mean():.3f} | "
                         f"{own.mean():.3f} | {diff.mean():+.3f} [{lo:+.3f}, {hi:+.3f}] |")
        L.append("")
    out = ROOT / "c3_analysis" / "own_tenant.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
