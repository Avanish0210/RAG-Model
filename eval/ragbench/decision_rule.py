"""E23/E25: size-based decision rule for tenant filtering in pgvector, calibrated on earlier runs
and evaluated on held-out runs.

    python -m ragbench.decision_rule --calibrate
    python -m ragbench.decision_rule --evaluate --runs Ha=<stamp>,Hb=<stamp>

Success per tenant: mean recall@10 (vs numpy exact) >= 0.98 and server p95 <= budget.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1] / "RAG-Research" / "results" / "c3"
OUT = Path(__file__).resolve().parents[1] / "RAG-Research" / "results" / "decision_rule"
E11 = ["20261222-093508", "20261222-155430", "20261222-203219", "20261223-010358"]
E15 = ["20261223-073736", "20261223-094350", "20261223-121759", "20261223-144340"]
BUDGETS = (20, 50, 100)
RECALL_MIN = 0.98
SINGHAL_N = 145_000

# Fixed in E25 before any held-out run (do not edit after the held-out runs exist).
PRIMARY = {"exact": {20: 2846, 50: 9683, 100: 24453}, "half": {20: 11354, 50: 39375, 100: 100876}}
SECONDARY = {"exact": {20: 3102, 50: 8333, 100: 14797}, "half": {20: 10350, 50: 22187, 100: 44407}}


def tenant_points(stamp: str, strategy: str) -> pd.DataFrame:
    pq = pd.read_csv(ROOT / stamp / "per_query.csv")
    x = pq[pq.strategy == strategy]
    return x.groupby("tenant").agg(N=("tenant_size", "first"), p95=("latency_ms", lambda v: np.percentile(v, 95)))


def calibrate() -> None:
    for name, runs, strat in (("exact", E11, "exact"), ("half", E15, "x_exact_halfvec")):
        p = pd.concat([tenant_points(r, strat) for r in runs])
        a, b = np.polyfit(np.log(p.N), np.log(p.p95), 1)
        r2 = np.corrcoef(np.log(p.N), np.log(p.p95))[0, 1] ** 2
        fit = {B: round(float(np.exp((np.log(B) - b) / a))) for B in BUDGETS}
        emp = {B: int(p[p.p95 > B].N.min()) for B in BUDGETS}
        print(f"{name}: n={len(p)} slope={a:.3f} r2={r2:.3f} fit={fit} first_over_budget={emp}")


def per_tenant(stamp: str) -> pd.DataFrame:
    pq = pd.read_csv(ROOT / stamp / "per_query.csv")
    g = pq.groupby(["strategy", "tenant"]).agg(
        N=("tenant_size", "first"), recall=("recall@10", "mean"), ndcg=("ndcg@10", "mean"),
        p95=("latency_ms", lambda v: np.percentile(v, 95)), nq=("qid", "nunique"))
    return g.reset_index()


def ladder(n: int, th: dict, B: int) -> str:
    if n < th["exact"][B]:
        return "exact"
    if n < th["half"][B]:
        return "x_exact_halfvec"
    return "partition_default"


def evaluate(runs: dict[str, str]) -> str:
    lines = ["# E23 decision-rule evaluation", "",
             f"Success: tenant mean recall@10 >= {RECALL_MIN} and p95 <= B. Shares of tenants (query-weighted in brackets).", ""]
    for label, stamp in runs.items():
        t = per_tenant(stamp)
        ok = t.assign(ok=lambda d: d.recall >= RECALL_MIN)
        exact_ndcg = t[t.strategy == "exact"].set_index("tenant").ndcg
        tenants = t[t.strategy == "exact"].set_index("tenant")
        lines += [f"## {label} ({stamp}), {len(tenants)} tenants", "",
                  "| B ms | policy | tenants OK | query-weighted | mean nDCG change vs exact | fails: recall / latency |",
                  "|---|---|---|---|---|---|"]
        by = {s: d.set_index("tenant") for s, d in t.groupby("strategy")}
        for B in BUDGETS:
            pol = {
                "rule R (primary)": lambda n, B=B: ladder(n, PRIMARY, B),
                "rule R' (secondary)": lambda n, B=B: ladder(n, SECONDARY, B),
                "Singhal ladder": lambda n: "x_exact_halfvec" if n < SINGHAL_N else "partition_default",
                "planner default": lambda n: "planner_default",
                "partitions for all": lambda n: "partition_default",
                "exact for all": lambda n: "exact",
            }
            res = {}
            for name, f in pol.items():
                good = w = rfail = lfail = 0
                dn = []
                if any(f(int(n)) not in by for n in tenants.N):
                    continue  # strategy not run here
                for ten, row in tenants.iterrows():
                    s = f(int(row.N))
                    r = by[s].loc[ten]
                    rec_ok, lat_ok = r.recall >= RECALL_MIN, r.p95 <= B
                    good += rec_ok and lat_ok
                    w += (rec_ok and lat_ok) * r.nq
                    rfail += not rec_ok
                    lfail += not lat_ok
                    dn.append(r.ndcg - exact_ndcg[ten])
                res[name] = (good / len(tenants), w / tenants.nq.sum(), float(np.nanmean(dn)), rfail, lfail)
            # oracle: any strategy meeting both
            good = sum(any((by[s].loc[ten].recall >= RECALL_MIN) and (by[s].loc[ten].p95 <= B) for s in by if ten in by[s].index)
                       for ten in tenants.index)
            for name, (sh, qw, dn, rf, lf) in res.items():
                lines.append(f"| {B} | {name} | {sh:.1%} | {qw:.1%} | {dn:+.4f} | {rf} / {lf} |")
            lines.append(f"| {B} | oracle (upper bound) | {good / len(tenants):.1%} | | | |")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--evaluate", action="store_true")
    ap.add_argument("--runs", default="")
    a = ap.parse_args()
    if a.calibrate:
        calibrate()
    if a.evaluate:
        runs = dict(kv.split("=") for kv in a.runs.split(",") if kv)
        md = evaluate(runs)
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "decision_rule.md").write_text(md, encoding="utf-8")
        print(md)


if __name__ == "__main__":
    main()
