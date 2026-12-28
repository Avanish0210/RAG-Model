"""E54 (exploratory, asked for by the review of version 5): how the learned fixed ef varies between operators.

    python -m ragbench.transfer_spread     -> results/transfer/spread.md, spread.csv

An operator has one group of logged tenants. For 5,000 random groups per case: the share of the other tenants that meet the target with the
value learned from that group (the rule of ragbench.transfer). "strict" allows no miss among the 40 logged tenants (risk 1/41).
"""
import numpy as np
import pandas as pd

from . import config
from .paper_figures_v2 import MODELS, runs
from .transfer import TARGETS, TOL, load, safest

DRAWS = 5000
rng, rows = np.random.default_rng(54), []
for corpus, folder, rep in (("hosts", "calib_ms", 0), ("hosts, second seed", "calib_ms", 1), ("sites", "calib_se", 0), ("sites, second seed", "calib_se", 1)):
    for m in MODELS:
        M, size, efs, T, L = load(folder, runs(folder, m)[rep])
        E, C = (np.array([np.append(M[t, s].mean(0), 1) for t in T]) for s in ("own_eval", "own_cal"))
        for d in range(DRAWS):
            p = rng.permutation(len(T))
            for n in (20, 40):
                tr, te = p[:n], p[n:]
                for g in TARGETS:
                    low = C[tr] < g - TOL
                    for rule, a in (("5% rule", 0.05), ("strict", 1 / (n + 1))):
                        k = safest(low, a + 1e-12)
                        rows.append((corpus, m, g, n, rule, (E[te, k] >= g - TOL).mean(), L[te, k].mean()))
D = pd.DataFrame(rows, columns="corpus model target n rule share ms".split())
f = lambda by: D.groupby(by, sort=False).agg(mean=("share", "mean"), below95=("share", lambda v: (v < .95 - TOL).mean()), below90=("share", lambda v: (v < .9 - TOL).mean()), p5=("share", lambda v: v.quantile(.05)), ms=("ms", "mean"))
out = f(["corpus", "n", "rule"]).round(4).to_string() + "\n\n" + f(["corpus", "n", "rule", "model", "target"]).round(3).to_string()
(config.subdir("results", "transfer") / "spread.md").write_text("# E54: spread between random groups of logged tenants\n\n" + out, encoding="utf-8")
f(["corpus", "n", "rule", "model", "target"]).to_csv(config.subdir("results", "transfer") / "spread.csv")
print(out)
