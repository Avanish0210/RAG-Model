"""E51 (exploratory, no new runs): every policy from the same 2,000 calibration draws, and borrowed queries as a check of a given setting.

    python -m ragbench.calib_final      -> results/calib_analysis/final_policies.csv, final_check.csv, final.md
    python -m ragbench.calib_final --hosts    E53: the same on the MS MARCO hosts -> hosts_policies.csv, hosts_check.csv, hosts.md
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from . import calib_policy as cp
from . import config

DRAWS, POOLED = 2000, 200
CORP = {"constructed": ("calib", ["run", "tenant"]), "sites": ("calib_se", ["tenant"]), "hosts": ("calib_ms", ["tenant"])}
TARGETS = (0.95, 0.98)
OUT = config.subdir("results", "calib_analysis")


def bound(M, rng):
    """One-sided 95% bootstrap lower bound of the mean recall at every step (the rule of calib_policy.choose)."""
    n = len(M)
    return np.percentile(rng.multinomial(n, np.full(n, 1 / n), cp.BOOT) / n @ M, 5, axis=0)


def pick(B, target):
    ok = B >= target - 1e-9
    return np.where(ok.any(1), ok.argmax(1), B.shape[1])


def one(job):
    corpus, model, layout, run, seed = job
    cp.DIR = CORP[corpus][0]
    rng = np.random.default_rng([51, seed])
    m, size, efs = cp.matrices(run)
    x = pd.read_csv(config.subdir("results", cp.DIR) / run / "latency.csv").groupby(["tenant", "ef"]).ms.median().unstack()
    ten, n = [int(t) for t in size.index], len(efs)
    pool = {s: np.array([bound(np.vstack([cp.sub(m[t, s], min(cp.N_CAL, len(m[t, s])), rng) for t in ten if (t, s) in m]), rng)
                         for _ in range(POOLED)]) for s in ("borrowed", "own_cal")}
    up = {f: np.append(np.searchsorted(efs, f * np.array(efs)), n) for f in (2, 3, 4)}
    P, C = [], []
    for t in ten:
        if (t, "own_eval") not in m or len(m[t, "own_eval"]) < cp.MIN_EVAL:
            continue
        E = np.append(m[t, "own_eval"].mean(0), 1.0)
        lat = np.append(x.loc[t, efs].to_numpy(), x.loc[t, 0])
        B = {s: np.array([bound(cp.sub(m[t, s], cp.N_CAL, rng), rng) for _ in range(DRAWS)])
             for s in ("stored", "borrowed", "own_cal") if (t, s) in m and len(m[t, s]) >= cp.N_CAL}
        for g in TARGETS:
            k = {s: pick(b, g) for s, b in B.items()}
            pb, po = pick(pool["borrowed"], g), pick(pool["own_cal"], g)
            nolog = np.maximum(k["borrowed"], pb[np.arange(DRAWS) % POOLED])
            pol = {"default ef 40": np.array([0]), "stored vectors": k["stored"], **{f"stored x{f}": u[k["stored"]] for f, u in up.items()},
                   "borrowed": k["borrowed"], "borrowed, one ef for all": pb, "pooled own logs, one ef for all": po,
                   "procedure, no log": nolog, "procedure, with log": k.get("own_cal", nolog), "fixed 320": np.array([efs.index(320)])}
            if "own_cal" in k:
                pol["own log (50)"] = k["own_cal"]
            for p, i in pol.items():
                P.append((corpus, model, g, run, t, int(size[t]), p, (E[i] >= g - 1e-9).mean(), lat[i].mean(), (i == n).mean()))
            for s, b in B.items():
                for j, ef in enumerate(efs):
                    C.append((corpus, model, g, layout, t, ef, s, bool(E[j] >= g - 1e-9), (b[:, j] >= g - 1e-9).mean()))
    return P, C


def main(corpora=("constructed", "sites"), name="final", workers=6, limit=None):
    from .paper_figures_v2 import MODELS, runs
    jobs = [(c, m, i, r) for c in corpora for m in MODELS for i, r in enumerate(runs(CORP[c][0], m)[:limit])]
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(one, [(*j, k) for k, j in enumerate(jobs)]))
    P = pd.DataFrame(sum((r[0] for r in res), []), columns="corpus model target run tenant size policy met ms exact_share".split())
    C = pd.DataFrame(sum((r[1] for r in res), []), columns="corpus model target layout tenant ef source good approved".split())
    P.to_csv(OUT / f"{name}_policies.csv", index=False)
    C.to_csv(OUT / f"{name}_check.csv", index=False)
    report(P, C, name)


def report(P, C, name="final"):
    rng = np.random.default_rng(52)
    ci = lambda v: f"[{np.nanpercentile(v, 2.5):.3f}, {np.nanpercentile(v, 97.5):.3f}]"
    L = [f"# E51: {DRAWS} calibration draws per tenant (exploratory, no new runs)", ""]
    for (c, m, g), d in P.groupby(["corpus", "model", "target"], sort=False):
        w = {k: d.groupby([*CORP[c][1], "policy"])[k].mean().unstack() for k in ("met", "ms")}
        L += [f"## {c} {m} {g}", "", "| policy | units | share meeting target | minus borrowed, paired | mean ms | borrowed time / this | exact share |", "|---|---|---|---|---|---|---|"]
        for p in d.policy.unique():
            q = pd.DataFrame({"a": w["met"][p], "b": w["met"]["borrowed"], "u": w["ms"][p], "v": w["ms"]["borrowed"]}).dropna().to_numpy()
            r = q[rng.integers(0, len(q), (4000, len(q)))].mean(1)
            a, b, u, v = q.mean(0)
            L.append(f"| {p} | {len(q)} | {a:.3f} {ci(r[:, 0])} | {a - b:+.3f} {ci(r[:, 0] - r[:, 1])} | {u:.3f} | {v / u:.2f} {ci(r[:, 3] / r[:, 2])} | {d[d.policy == p].exact_share.mean():.3f} |")
        o = w["ms"]["borrowed"] / w["ms"]["borrowed, one ef for all"].mean()
        L += ["", f"per tenant borrowed over pooled borrowed time: {o.mean():.2f}", ""]
    a = P.groupby(["policy", "corpus", "model", "target"]).agg(met=("met", "mean"), ms=("ms", "mean"))
    L += [f"## Over the {len(a.groupby(level=[1, 2, 3]))} cases", "", "| policy | cases >= 95% | worst | mean ms |", "|---|---|---|---|"]
    L += [f"| {p} | {(d.met >= .95).sum()} | {d.met.min():.3f} | {d.ms.mean():.3f} |" for p, d in a.groupby("policy")]
    L += ["", "# Check of a given setting", ""]
    C = C.assign(cl=C.corpus + C.layout.where(C.corpus == "constructed", 0).astype(str) + "/" + C.tenant.astype(str))

    def rates(d):
        z = d.assign(bad=~d.good, wa=~d.good * d.approved, ga=d.good * d.approved).groupby("cl")[["bad", "wa", "good", "ga"]].sum().to_numpy(float)
        s, b = z.sum(0), z[rng.integers(0, len(z), (4000, len(z)))].sum(1)
        with np.errstate(all="ignore"):
            return f"{int(s[0])} ({int((z[:, 0] > 0).sum())} tenants) | {s[1] / s[0] if s[0] else np.nan:.3f} {ci(b[:, 1] / b[:, 0]) if s[0] else ''} | {int(s[2])} | {s[3] / s[2]:.3f} {ci(b[:, 3] / b[:, 2])}"
    H = "| too low | wrongly approved | good | good approved |\n"
    for c in (None, *C.corpus.unique()):
        L += [f"## {c or 'all cases'}", "", "| ef | source " + H + "|---|---|---|---|---|---|"]
        for ef in (*sorted(C.ef.unique()), "all"):
            for s in ("stored", "borrowed", "own_cal"):
                d = C[(C.source == s) & ((C.ef == ef) | (ef == "all")) & ((C.corpus == c) | (c is None))]
                L.append(f"| {ef} | {s} | {rates(d)} |")
        L.append("")
    L += ["## By case, ef 40 and 320", "", "| case | ef | source " + H + "|---|---|---|---|---|---|---|"]
    L += [f"| {c} {m} {g} | {ef} | {s} | {rates(d)} |" for (c, m, g, ef, s), d in C[C.ef.isin([40, 320])].groupby(["corpus", "model", "target", "ef", "source"], sort=False)]
    (OUT / f"{name}.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    if "--report" in sys.argv:
        report(pd.read_csv(OUT / "final_policies.csv"), pd.read_csv(OUT / "final_check.csv"))
    elif "--hosts" in sys.argv:
        main(("hosts",), "hosts", workers=2, limit=1)
    else:
        main()
