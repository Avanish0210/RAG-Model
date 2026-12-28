"""Post hoc for E40/E45 (chosen after seeing the results, so exploratory): the same fixed ef for everybody, without any
calibration, against per-tenant borrowed calibration. Also the borrowed policy's cost by tenant size.

    python -m ragbench.calib_posthoc --runs a,b --out arctic [--dir calib_se]
"""
import argparse

import numpy as np
import pandas as pd

from . import config

ap = argparse.ArgumentParser()
ap.add_argument("--runs", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--dir", default="calib")
a = ap.parse_args()
rows, lat = [], []
for r in a.runs.split(","):
    root = config.subdir("results", a.dir) / r
    d = pd.read_csv(root / "recall.csv")
    e = d[d.source == "own_eval"].groupby(["tenant", "tenant_size", "ef"])["recall@10"].agg(["mean", "size"]).reset_index()
    l = pd.read_csv(root / "latency.csv").groupby(["tenant", "ef"]).ms.median().rename("ms").reset_index()
    rows.append(e[e["size"] >= 50].merge(l, on=["tenant", "ef"]).assign(run=r))
x = pd.concat(rows)
L = [f"# Post hoc: one fixed ef without calibration ({a.out})", "", f"runs: {a.runs}", "",
     "| ef for everybody | units | share >= 0.95 | share >= 0.98 | lowest tenant recall | median ms, mean over tenants | median over tenants |", "|---|---|---|---|---|---|---|"]
for ef, g in x.groupby("ef"):
    L.append(f"| {ef} | {len(g)} | {(g['mean'] >= .95 - 1e-9).mean():.3f} | {(g['mean'] >= .98 - 1e-9).mean():.3f} | {g['mean'].min():.3f} | {g.ms.mean():.3f} | {g.ms.median():.3f} |")
b = [pd.read_csv(config.subdir("results", "calib_analysis") / f"{a.out}_{t}.csv").assign(target=t) for t in (0.95, 0.98)]
b = pd.concat(b)
b["group"] = pd.cut(b["size"], [0, 3000, 10000, 30000, 10**9], labels=["1-3k docs", "3-10k", "10-30k", ">30k"])
q = b[b.policy.isin(["borrowed", "borrowed, one ef for all", "own log (50)"])]
L += ["", "Borrowed and rivals by tenant size:", "", "| target | policy | size | units | share meeting | mean ms | median ms | exact share |", "|---|---|---|---|---|---|---|---|"]
for (t, p, s), g in q.groupby(["target", "policy", "group"], observed=True):
    L.append(f"| {t} | {p} | {s} | {len(g)} | {g.met.mean():.3f} | {g.ms.mean():.3f} | {g.ms.median():.3f} | {g.exact_share.mean():.3f} |")
md = "\n".join(L)
(config.subdir("results", "calib_analysis") / f"{a.out}_posthoc.md").write_text(md, encoding="utf-8")
print(md)
