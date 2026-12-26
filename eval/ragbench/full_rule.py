"""Exploratory, asked for by the reviews of versions 6 and 6.1: whole pieces of advice scored as one system on existing runs, all on the same draws.

    python -m ragbench.full_rule      -> results/transfer/full_rule.md

40 random logged tenants. A new tenant no larger than the largest logged one gets the learned value, any other one the setting from 50 generated questions (full rule).
"generated for all" uses generated questions for every new tenant; the settings of each tenant come from 200 draws of 50 questions.
"""
import numpy as np
import pandas as pd

from . import calib_policy as cp, config
from .paper_figures_v2 import MODELS, runs
from .transfer import N_PROBE, TARGETS, TOL, load, safest

DRAWS = 2000
rng, rows = np.random.default_rng(61), []
for lab, folder in (("hosts", "calib_ms"), ("sites", "calib_se_gen")):
    for m in MODELS:
        M, size, efs, T, L = load(folder, runs(folder, m)[0])
        E, C = (np.array([np.append(M[t, s].mean(0), 1) for t in T]) for s in ("own_eval", "own_cal"))
        z, n = np.array([size[t] for t in T]), len(T)
        for g in TARGETS:
            low = C < g - TOL
            G, B = (np.array([[cp.choose(cp.sub(M[t, s], N_PROBE, rng), g, rng) for _ in range(200)] for t in T]) for s in ("generated", "borrowed"))
            for d in range(DRAWS):
                p = rng.permutation(n)
                tr, te = p[:40], p[40:]
                k = np.full(len(te), safest(low[tr]))
                big, j = z[te] > z[tr].max(), rng.integers(0, 200, len(te))
                q = {"learned": k, "full rule": np.where(big, G[te, j], k), "generated for all": G[te, j], "borrowed for all": B[te, j], "ef 320": np.full(len(te), efs.index(320))}
                for name, v in q.items():
                    met = E[te, v] >= g - TOL
                    rows.append((lab, m, g, name, met.mean(), L[te, v].mean(), big.mean(), met.mean() < .95 - TOL))
D = pd.DataFrame(rows, columns="corpus model target rule met ms larger below95".split())
c = D.groupby(["corpus", "rule", "model", "target"])[["met", "ms", "larger", "below95"]].mean()
text = "\n\n".join(["# The whole advice as one system (exploratory)", c.groupby(["corpus", "rule"]).agg(met=("met", "mean"), worst=("met", "min"), ms=("ms", "mean"), larger=("larger", "mean"), groups_below95=("below95", "mean")).round(4).to_string(), c.round(3).to_string()])
(config.subdir("results", "transfer") / "full_rule.md").write_text(text, encoding="utf-8")
print(text)
