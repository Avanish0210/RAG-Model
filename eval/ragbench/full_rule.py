"""Exploratory, asked for by the review of version 6: the whole advice scored as one system on existing runs.

    python -m ragbench.full_rule      -> results/transfer/full_rule.md

40 random logged tenants. A new tenant no larger than the largest logged one gets the learned value, any other one the setting from 50 generated questions.
"""
import numpy as np
import pandas as pd

from . import calib_policy as cp, config
from .paper_figures_v2 import MODELS, runs
from .transfer import N_PROBE, TARGETS, TOL, load, safest

rng, rows = np.random.default_rng(61), []
for lab, folder in (("hosts", "calib_ms"), ("sites", "calib_se_gen")):
    for m in MODELS:
        M, size, efs, T, L = load(folder, runs(folder, m)[0])
        E, C = (np.array([np.append(M[t, s].mean(0), 1) for t in T]) for s in ("own_eval", "own_cal"))
        z, n = np.array([size[t] for t in T]), len(T)
        for g in TARGETS:
            low = C < g - TOL
            for d in range(200):
                p = rng.permutation(n)
                tr, te = p[:40], p[40:]
                k = np.full(len(te), safest(low[tr]))
                big = z[te] > z[tr].max()
                r = k.copy()
                for i in np.flatnonzero(big):
                    r[i] = cp.choose(cp.sub(M[T[te[i]], "generated"], N_PROBE, rng), g, rng)
                for name, q in (("learned", k), ("full rule", r)):
                    met = E[te, q] >= g - TOL
                    rows.append((lab, m, g, name, met.mean(), L[te, q].mean(), big.mean(), met.mean() < .95 - TOL))
D = pd.DataFrame(rows, columns="corpus model target rule met ms larger below95".split())
c = D.groupby(["corpus", "rule", "model", "target"])[["met", "ms", "larger", "below95"]].mean()
text = "\n\n".join(["# The whole advice as one system (exploratory)", c.groupby(["corpus", "rule"]).agg(met=("met", "mean"), worst=("met", "min"), ms=("ms", "mean"), larger=("larger", "mean"), groups_below95=("below95", "mean")).round(4).to_string(), c.round(3).to_string()])
(config.subdir("results", "transfer") / "full_rule.md").write_text(text, encoding="utf-8")
print(text)
