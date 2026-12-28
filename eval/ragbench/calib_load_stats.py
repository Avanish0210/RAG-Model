"""E55 summary: median over repetitions per arm, then ratios over the six cases (model x target) as geometric means.

    python -m ragbench.calib_load_stats      -> results/calib_load/summary.md, summary.csv
    python -m ragbench.calib_load_stats --gen      -> the same in results/calib_load_gen (E58)
"""
import json
import sys

import numpy as np
import pandas as pd

from . import config

GEN = "--gen" in sys.argv
ROOT = config.subdir("results", "calib_load_gen" if GEN else "calib_load")
rows, met = [], []
for p in sorted(ROOT.glob("*/cells.csv")):
    man = json.loads((p.parent / "manifest.json").read_text())
    x = pd.read_csv(p)
    assert len(x) == len(man["order"]) and man["tenants"] == 130, p
    rows.append(x.assign(model=man["args"]["model"].split("/")[-1].split(":")[0]))
    met += [(rows[-1].model.iloc[0], a, man["mean_ef"][a], *v.values()) for a, v in man["met"].items()]
D = pd.concat(rows)
assert D.model.nunique() == len(rows) == 3
A = D.groupby(["model", "clients", "arm"])[["tps", "p50", "p95", "p99"]].median()
spread = D.groupby(["model", "clients", "arm"]).tps.agg(lambda v: v.max() / v.min() - 1)
A.assign(spread=spread).to_csv(ROOT / "summary.csv")
R = []
for (m, k), _ in D.groupby(["model", "clients"]):
    for g in ("95", "98"):
        a = lambda arm: A.loc[(m, k, arm)]
        for name, u, v in (("one / ef320", a("one" + g), a("ef320")), ("one / borrowed", a("one" + g), a("bor" + g)), ("borrowed / ef320", a("bor" + g), a("ef320")),
                              *((("generated / " + n, a("gen" + g), a(v)) for n, v in (("ef320", "ef320"), ("borrowed", "bor" + g), ("one", "one" + g))) if GEN else ())):
            R.append((name, k, m, g, u.tps / v.tps, u.p95 / v.p95))
R = pd.DataFrame(R, columns="ratio clients model target tps p95".split())
gm = lambda v: np.exp(np.log(v).mean())
G = R.groupby(["ratio", "clients"]).agg(tps=("tps", gm), tps_min=("tps", "min"), tps_max=("tps", "max"), cases_faster=("tps", lambda v: int((v > 1).sum())), p95=("p95", gm))
text = "\n\n".join(["# E58: many users at once, with generated questions" if GEN else "# E55: many users at once", G.round(3).to_string(), R[R.clients == 16].round(3).to_string(index=False), A.round(2).to_string(),
                      pd.DataFrame(met, columns=["model", "arm", "mean ef", "hosts at 0.95", "hosts at 0.98"]).round(3).to_string(index=False),
                      f"largest spread between repetitions (max/min - 1): {spread.max():.3f}, median {spread.median():.3f}"])
(ROOT / "summary.md").write_text(text, encoding="utf-8")
print(text)
