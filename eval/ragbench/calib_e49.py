"""E49: third embedding model. Policies, margins, procedure and hypotheses H35-H38, from its six runs.

    python -m ragbench.calib_e49      -> results/calib_analysis/{marco,se_marco}*.csv|md, margin_marco.csv|md, e49.md
"""
import json
import sys

import numpy as np
import pandas as pd

from . import calib_margin as cm
from . import calib_policy as cp
from . import config

RES = config.subdir("results")
OUT = RES / "calib_analysis"


def runs(folder):
    r = [p.parent.name for p in sorted((RES / folder).glob("*/manifest.json")) if "msmarco" in json.loads(p.read_text())["args"]["model"]]
    return [x for x in r if (RES / folder / x / "latency.csv").exists()]


def boot(v, rng):
    b = v[rng.integers(0, len(v), (4000, len(v)))].mean(1)
    return f"{v.mean():.3f} [{np.percentile(b, 2.5):.3f}, {np.percentile(b, 97.5):.3f}]"


def main():
    a, b = runs("calib"), runs("calib_se")
    assert (len(a), len(b)) == (4, 2), (a, b)
    for folder, rs, out in (("calib", a, "marco"), ("calib_se", b, "se_marco")):
        sys.argv = ["x", "--runs", ",".join(rs), "--out", out, "--dir", folder] + (["--by-tenant"] if out == "se_marco" else [])
        cp.main()
    keep = {n: (OUT / n).read_bytes() for n in ("margin.csv", "margin.md")}          # E48 output stays as it was
    cm.SETS = {("constructed", "marco"): ("calib", ",".join(a)), ("sites", "marco"): ("calib_se", ",".join(b))}
    cm.main()
    for n, old in keep.items():
        (OUT / n).replace(OUT / n.replace("margin", "margin_marco"))
        (OUT / n).write_bytes(old)
    rng = np.random.default_rng(49)
    d = pd.concat([pd.read_csv(RES / "calib_se" / r / "recall.csv") for r in b])
    m = d[d.ef == 40].groupby(["tenant", "source"])["recall@10"].mean().unstack()
    over, below = (m.stored > m.own_eval).mean(), (m.borrowed <= m.own_eval).mean()
    pol = lambda f, t: pd.read_csv(OUT / f"{f}_{t}.csv")
    share = lambda f, t, p, u: pol(f, t)[lambda x: x.policy == p].groupby(u).met.mean().to_numpy()
    con, sit = share("marco", 0.95, "borrowed", ["run", "tenant"]), share("se_marco", 0.95, "borrowed", ["tenant"])
    gap = share("se_marco", 0.98, "borrowed", ["tenant"]) - share("se_marco", 0.98, "stored vectors", ["tenant"])
    g = pd.read_csv(OUT / "margin_marco.csv")
    g = g[(g.corpus == "sites") & (g.target == 0.98)].groupby(["tenant", "policy"]).met.mean().unstack()
    riv = (g["borrowed"] - g["stored x4"]).to_numpy()
    ok = lambda c: "HELD" if c else "FAILED"
    L = ["# E49: hypotheses for the third model (msmarco-distilbert-cos-v5)", "", f"runs: {a} {b}", "",
         f"- recall at ef 40 on the sites: stored {m.stored.mean():.3f}, own {m.own_eval.mean():.3f}, borrowed {m.borrowed.mean():.3f}",
         f"- H35 {ok(over >= .9 and below >= .8)}: stored above own in {over:.3f} of sites; borrowed at or below own in {below:.3f}",
         f"- H36 {ok(con.mean() >= .95 and sit.mean() >= .95)}: borrowed meets 0.95: constructed {boot(con, rng)}, sites {boot(sit, rng)}",
         f"- H37 {ok(gap.mean() >= .2)}: borrowed minus stored at 0.98, sites {boot(gap, rng)}",
         f"- H38 {ok(riv.mean() >= .02)}: borrowed minus stored x4 at 0.98, sites {boot(riv, rng)}"]
    (OUT / "e49.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
