"""E56 extras for the paper (descriptive): intervals and time ratios over tenants, larger half, and reported against true recall at ef 40.

    python -m ragbench.generated_stats      -> results/transfer/generated.md
"""
import numpy as np
import pandas as pd

from . import config
from .paper_figures_v2 import MODELS, runs

R, rng, out = config.subdir("results"), np.random.default_rng(56), []
for name, folder, lab in (("ms_sites", "calib_ms", "hosts"), ("se_gen", "calib_se_gen", "sites")):
    d = pd.read_csv(R / "transfer" / f"{name}.csv")
    d = d[d.n_log == 40]
    d["model"] = d.model.str.split("/").str[-1]
    size = d.groupby("tenant")["size"].first()
    big = size.rank(method="first") > len(size) // 2
    M, L = (d.pivot_table(index="tenant", columns=["policy", "model", "target"], values=c) for c in ("met", "ms"))
    for part, keep in (("all", big | True), ("larger half", big), ("smaller half", ~big)):
        m, l = ({p: x.loc[keep, p].to_numpy() for p in ("generated", "borrowed", "fixed", "ef 320")} for x in (M, L))
        n = int(keep.sum())
        i = rng.integers(0, n, (4000, n))
        q = lambda v: "[%.3f, %.3f]" % tuple(np.percentile(v, [2.5, 97.5]))
        for p in m:
            out.append(f"{lab}, {part} (n={n}), {p}: met {m[p].mean():.4f} {q(m[p].mean(1)[i].mean(1))}, cases {np.round(m[p].mean(0), 3).tolist()}, ms {l[p].mean():.3f}")
        for a, b in (("generated", "borrowed"), ("generated", "fixed"), ("generated", "ef 320")):
            x, y = l[a].mean(1), l[b].mean(1)
            out.append(f"{lab}, {part}: time {a} / {b} {x.mean() / y.mean():.3f} {q(x[i].mean(1) / y[i].mean(1))}")
    for mod in MODELS:
        x = pd.read_csv(R / folder / runs(folder, mod)[0] / "recall.csv")
        w = x[x.ef == 40].groupby(["tenant", "source"])["recall@10"].mean().unstack()
        out.append(f"{lab}, {mod}, ef 40: " + ", ".join(f"{s} {w[s].mean():.3f}" for s in ("own_eval", "generated", "borrowed", "stored"))
                   + f"; share of tenants where generated > own {(w.generated > w.own_eval).mean():.3f}, stored > own {(w.stored > w.own_eval).mean():.3f}; correlation with own: gen {w.generated.corr(w.own_eval):.2f}, bor {w.borrowed.corr(w.own_eval):.2f}")
(R / "transfer" / "generated.md").write_text("# E56 extras\n\n" + "\n".join("- " + x for x in out), encoding="utf-8")
print("\n".join(out))
