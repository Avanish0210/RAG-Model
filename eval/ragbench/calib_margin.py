"""E48 (exploratory): stored vectors plus a safety margin, and the five-step procedure, on the E46/E47 raw files.

    python -m ragbench.calib_margin        -> results/calib_analysis/margin.md, margin.csv
"""
import numpy as np
import pandas as pd

from . import calib_policy as cp
from . import config

SETS = {("constructed", "arctic"): ("calib", "20261225-170022,20261225-170803,20261225-171558,20261225-172249"),
        ("constructed", "nomic"): ("calib", "20261225-173015,20261225-174523,20261225-180030,20261225-181358"),
        ("sites", "arctic"): ("calib_se", "20261226-000507,20261226-001235"),
        ("sites", "nomic"): ("calib_se", "20261226-002000,20261226-003327")}
MARGINS = (2, 3, 4)


def raised(k, m, efs):
    """Ladder index of the first step at or above m times step k; len(efs) = exact scan."""
    return len(efs) if k == len(efs) else int(np.searchsorted(efs, m * efs[k]))


def score(run, target, rng):
    m, size, efs = cp.matrices(run)
    ten = [int(t) for t in size.index]
    x = pd.read_csv(config.subdir("results", cp.DIR) / run / "latency.csv").groupby(["tenant", "ef"]).ms.median().unstack()
    draw = lambda t, s: cp.choose(cp.sub(m[t, s], cp.N_CAL, rng), target, rng)
    pooled = [cp.choose(np.vstack([cp.sub(m[t, "borrowed"], cp.N_CAL, rng) for t in ten]), target, rng) for _ in range(10)]
    out = []
    for t in ten:
        if (t, "own_eval") not in m or len(m[t, "own_eval"]) < cp.MIN_EVAL:
            continue
        E = np.append(m[t, "own_eval"].mean(0), 1.0)
        lat = np.append(x.loc[t, efs].to_numpy(), x.loc[t, 0])
        st, bo = ([draw(t, s) for _ in range(cp.DRAWS)] for s in ("stored", "borrowed"))
        nolog = [max(b, pooled[i % len(pooled)]) for i, b in enumerate(bo)]
        own = (t, "own_cal") in m and len(m[t, "own_cal"]) >= cp.N_CAL
        P = {"stored vectors": st, **{f"stored x{f}": [raised(k, f, efs) for k in st] for f in MARGINS}, "borrowed": bo,
             "procedure, no log": nolog, "procedure, with log": [draw(t, "own_cal") for _ in range(cp.DRAWS)] if own else nolog}
        for p, k in P.items():
            k = np.asarray(k)
            out.append((run, t, int(size[t]), p, (E[k] >= target - 1e-9).mean(), lat[k].mean(), (k == len(efs)).mean()))
    return pd.DataFrame(out, columns=["run", "tenant", "size", "policy", "met", "ms", "exact"])


def main():
    rng, L, keep = np.random.default_rng(48), ["# E48: stored vectors plus a margin, and the five-step procedure (exploratory)", ""], []
    for (corpus, model), (folder, runs) in SETS.items():
        cp.DIR, unit = folder, ["tenant"] if folder == "calib_se" else ["run", "tenant"]
        for target in (0.95, 0.98):
            d = pd.concat([score(r, target, rng) for r in runs.split(",")])
            keep.append(d.assign(corpus=corpus, model=model, target=target))
            met, ms = (d.groupby([*unit, "policy"])[c].mean().unstack() for c in ("met", "ms"))
            b = rng.integers(0, len(met), (4000, len(met)))
            q = lambda v: f"[{np.percentile(v, 2.5):.3f}, {np.percentile(v, 97.5):.3f}]"
            L += [f"## {corpus}, {model}, target {target} ({len(met)} units)", "",
                  "| policy | share meeting target | minus borrowed, paired | mean ms | time / borrowed | exact share |", "|---|---|---|---|---|---|"]
            for p in d.policy.unique():
                a, f, u, v = met[p].to_numpy(), (met[p] - met["borrowed"]).to_numpy(), ms[p].to_numpy(), ms["borrowed"].to_numpy()
                L.append(f"| {p} | {a.mean():.3f} {q(a[b].mean(1))} | {f.mean():+.3f} {q(f[b].mean(1))} | {u.mean():.3f} | "
                         f"{u.mean() / v.mean():.2f} {q(u[b].mean(1) / v[b].mean(1))} | {d[d.policy == p].exact.mean():.3f} |")
            L.append("")
    out = config.subdir("results", "calib_analysis")
    pd.concat(keep).to_csv(out / "margin.csv", index=False)
    (out / "margin.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
