"""E40 stage 2: apply calibration policies to the runs of ragbench.calib and score them on held-out own queries.

    python -m ragbench.calib_policy --runs <stamp>,<stamp> --out arctic
Each policy sees only calibration queries. Random choices (which 50 queries, bootstrap) are averaged over DRAWS draws.
"""
import argparse
import json

import numpy as np
import pandas as pd

from . import config

DIR = "calib"          # results folder of the runs; calib_se for the Stack Exchange runs
DRAWS, BOOT, N_CAL, MIN_EVAL = 50, 200, 50, 50


def matrices(run):
    d = pd.read_csv(config.subdir("results", DIR) / run / "recall.csv")
    m = {}
    for (t, s), g in d.groupby(["tenant", "source"]):
        m[int(t), s] = g.pivot(index="qid", columns="ef", values="recall@10").to_numpy()
    return m, d.groupby("tenant").tenant_size.first(), sorted(d.ef.unique())


def choose(M, target, rng):
    """Index of the smallest ef whose one-sided 95% bootstrap lower bound reaches the target; len(efs) = exact scan."""
    n = len(M)
    w = rng.multinomial(n, np.full(n, 1 / n), BOOT) / n
    ok = np.percentile(w @ M, 5, axis=0) >= target - 1e-9
    return int(np.argmax(ok)) if ok.any() else M.shape[1]


def sub(M, n, rng):
    return M[rng.choice(len(M), n, replace=False)]


def score(run, target, rng):
    """One row per (tenant, policy): expected outcome over the calibration draws."""
    m, size, efs = matrices(run)
    ten = [int(t) for t in size.index]
    p = config.subdir("results", DIR) / run / "latency.csv"
    lat = None
    if p.exists():
        x = pd.read_csv(p).groupby(["tenant", "ef"]).ms.median().unstack()
        lat = {t: np.append(x.loc[t, efs].to_numpy(), x.loc[t, 0]) for t in ten if t in x.index}
    ev = [t for t in ten if (t, "own_eval") in m and len(m[t, "own_eval"]) >= MIN_EVAL]
    E = {t: np.append(m[t, "own_eval"].mean(0), 1.0) for t in ev}           # exact half precision: recall 1 (E43)
    out = []

    def add(name, picks):                                                    # picks: tenant -> chosen index per draw
        for t in ev:
            if t in picks:
                k = np.asarray(picks[t])
                out.append({"run": run, "tenant": t, "size": int(size[t]), "policy": name, "recall": E[t][k].mean(),
                            "met": (E[t][k] >= target - 1e-9).mean(), "exact_share": (k == len(efs)).mean(),
                            "ef": np.median(np.append(efs, np.inf)[k]), "ms": lat[t][k].mean() if lat and t in lat else np.nan})
    D = range(DRAWS)
    add("default ef 40", {t: [0] for t in ev})
    add("stored vectors", {t: [choose(sub(m[t, "stored"], N_CAL, rng), target, rng) for _ in D] for t in ev})
    add("borrowed", {t: [choose(sub(m[t, "borrowed"], N_CAL, rng), target, rng) for _ in D] for t in ev})
    for n in (10, 50):
        add(f"own log ({n})", {t: [choose(sub(m[t, "own_cal"], n, rng), target, rng) for _ in D] for t in ev
                              if (t, "own_cal") in m and len(m[t, "own_cal"]) >= n})
    for name, src in (("borrowed, one ef for all", "borrowed"), ("pooled own logs, one ef for all", "own_cal"), ("stored, one ef for all", "stored")):
        g = [choose(np.vstack([sub(m[t, src], min(N_CAL, len(m[t, src])), rng) for t in ten if (t, src) in m]), target, rng) for _ in range(10)]
        add(name, {t: g for t in ev})
    add("exact half precision", {t: [len(efs)] for t in ev})
    add("oracle", {t: [int(np.argmax(E[t] >= target - 1e-9))] for t in ev})
    safe = {t: (m[t, "borrowed"].mean(0), m[t, "stored"].mean(0), m[t, "own_eval"].mean(0)) for t in ev}
    return pd.DataFrame(out), safe, len(ten)


def main():
    global DIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--dir", default="calib")
    ap.add_argument("--by-tenant", action="store_true", help="the runs share their tenants: average a tenant's runs first (E45)")
    a = ap.parse_args()
    DIR, unit = a.dir, ["tenant"] if a.by_tenant else ["run", "tenant"]
    rng, L = np.random.default_rng(40), [f"# Calibration policies ({a.out})", "", f"runs: {a.runs}", ""]

    def ci(df, col):
        v = df.groupby(unit)[col].mean().to_numpy()
        b = v[rng.integers(0, len(v), (4000, len(v)))].mean(1)
        return f"{v.mean():.3f} [{np.percentile(b, 2.5):.3f}, {np.percentile(b, 97.5):.3f}]"
    for target in (0.95, 0.98):
        parts, safes, total = [], [], 0
        for r in a.runs.split(","):
            d, s, n = score(r, target, rng)
            parts.append(d)
            safes += [(t if a.by_tenant else (r, t), *(x[0] for x in v)) for t, v in s.items()]
            total += n
        d = pd.concat(parts)
        d.to_csv(config.subdir("results", "calib_analysis") / f"{a.out}_{target}.csv", index=False)
        L += [f"## Target mean recall@10 {target}: {len(safes)} (run, tenant) pairs with >= {MIN_EVAL} own evaluation queries, of {total} indexed", "",
              "| policy | pairs | share meeting target [95% CI] | mean recall | median ms (mean over tenants) | exact-scan share |", "|---|---|---|---|---|---|"]
        for p in d.policy.unique():
            x = d[d.policy == p]
            L.append(f"| {p} | {len(x)} | {ci(x, 'met')} | {x.recall.mean():.3f} | {ci(x, 'ms') if x.ms.notna().all() else '-'} | {x.exact_share.mean():.2f} |")
        w = d.pivot(index=["run", "tenant"], columns="policy", values="met")
        diff = (w["borrowed"] - w["stored vectors"]).groupby(level=unit).mean().to_numpy()
        b = diff[rng.integers(0, len(diff), (4000, len(diff)))].mean(1)
        L += ["", f"borrowed minus stored, paired: {diff.mean():+.3f} [{np.percentile(b, 2.5):+.3f}, {np.percentile(b, 97.5):+.3f}]", ""]
        ms = d.groupby(["policy", *unit]).ms.mean().unstack("policy")
        for other in ("borrowed, one ef for all", "own log (50)"):
            if other in ms and ms[[other, "borrowed"]].notna().any().all():
                x = ms[["borrowed", other]].dropna().to_numpy()
                b = x[rng.integers(0, len(x), (4000, len(x)))].mean(1)
                b = b[:, 0] / b[:, 1]
                L += [f"latency ratio borrowed / {other} (ratio of means, {len(x)} units): {x[:, 0].mean() / x[:, 1].mean():.2f} "
                      f"[{np.percentile(b, 2.5):.2f}, {np.percentile(b, 97.5):.2f}]", ""]
    f = pd.DataFrame(safes, columns=["u", "B", "S", "O"]).groupby("u")[["B", "S", "O"]].mean()
    B, S, O = (f[c].to_numpy() for c in "BSO")
    L += ["## Bias of each calibration source at ef 40 (source recall minus own recall, all available queries)", "",
          f"borrowed: mean {np.mean(B - O):+.3f}; at or below own in {np.mean(B <= O):.1%} of units",
          f"stored: mean {np.mean(S - O):+.3f}; at or below own in {np.mean(S <= O):.1%} of units"]
    md = "\n".join(L)
    (config.subdir("results", "calib_analysis") / f"{a.out}.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
