"""Exploratory (after the results, prompted by the second review of version 2): one fixed ef_search for every tenant.

    python -m ragbench.fixed_ef      -> results/calib_analysis/fixed_ef.md
Every fixed step in all twelve cases, and a leave-one-model-out check: the smallest step that serves >= 95% of tenants in every
case of two models, applied to the third.
"""
import numpy as np
import pandas as pd

from .paper_figures_v2 import CORP, MODELS, RES, policy, runs


def main():
    rng, R = np.random.default_rng(50), []
    for corpus, folder, unit in CORP:
        for m in MODELS:
            x = []
            for r in runs(folder, m):
                e = pd.read_csv(RES / folder / r / "recall.csv")
                e = e[e.source == "own_eval"].groupby(["tenant", "ef"])["recall@10"].agg(["mean", "size"]).reset_index()
                l = pd.read_csv(RES / folder / r / "latency.csv").groupby(["tenant", "ef"]).ms.median().rename("ms").reset_index()
                x.append(e[e["size"] >= 50].merge(l, on=["tenant", "ef"]).assign(run=r))
            x = pd.concat(x)
            for t in (0.95, 0.98):
                b = policy(corpus, m, t)
                b = b[b.policy == "borrowed"]
                w = x.assign(ok=x["mean"] >= t - 1e-9).groupby([*unit, "ef"])[["ok", "ms"]].mean().unstack("ef")
                k = rng.integers(0, len(w), (4000, len(w)))
                for ef in w.ok.columns:
                    v = w.ok[ef].to_numpy(float)
                    lo, hi = np.percentile(v[k].mean(1), [2.5, 97.5])
                    R.append((corpus, m, t, ef, v.mean(), lo, hi, w.ms[ef].mean(), b.met.mean(), b.ms.mean()))
    d = pd.DataFrame(R, columns="corpus model target ef met lo hi ms borrowed_met borrowed_ms".split())
    L = ["# One fixed ef_search for every tenant (exploratory, made after the results)", "", "| ef | cases with >= 95% of tenants | worst case | mean ms over 12 cases |", "|---|---|---|---|"]
    for ef, g in d.groupby("ef"):
        L.append(f"| {ef} | {(g.met >= .95).sum()} of 12 | {g.met.min():.3f} | {g.ms.mean():.2f} |")
    g = d[d.ef == 40]
    L += [f"| borrowed per tenant | {(g.borrowed_met >= .95).sum()} of 12 | {g.borrowed_met.min():.3f} | {g.borrowed_ms.mean():.2f} |", "", "## ef 240 and 320, by case", "",
          "| case | ef | share [95% CI] | ms | borrowed share | borrowed ms |", "|---|---|---|---|---|---|"]
    L += [f"| {r.corpus} {r.model} {r.target} | {r.ef} | {r.met:.3f} [{r.lo:.3f}, {r.hi:.3f}] | {r.ms:.2f} | {r.borrowed_met:.3f} | {r.borrowed_ms:.2f} |" for r in d[d.ef.isin([240, 320])].itertuples()]
    L += ["", "## Leave one model out: smallest step good in every case of the other two", ""]
    for m in MODELS:
        o = d[d.model != m].groupby("ef").met.min()
        ef = o[o >= .95].index.min()
        h = d[(d.model == m) & (d.ef == ef)]
        L.append(f"- held out {m}: chosen ef {ef}; " + "; ".join(f"{r.corpus} {r.target}: {r.met:.3f} [{r.lo:.3f}, {r.hi:.3f}]" for r in h.itertuples()))
    (RES / "calib_analysis" / "fixed_ef.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


main()
