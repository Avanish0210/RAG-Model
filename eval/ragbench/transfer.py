"""E52: settings for a tenant without a query log, learned from tenants that have one.

    python -m ragbench.transfer --dir calib_se --draws 200 --out dev_sites

Per draw, N random tenants act as "logged" and all others as "new". For every tenant, recall at each ef is probed with 50 borrowed
queries and 50 of its own stored vectors. The logged tenants also supply log recall (own_cal). A new tenant is scored on own_eval only.
  transfer : log(1 - recall) regressed on both probes and log(ef) over the logged tenants, then a safety shift lam, the smallest for
             which the share of logged tenants below the target, (misses + 1) / (N + 1), is <= ALPHA (leave-one-tenant-out predictions)
  split    : the same, but half of the logged tenants fit the regression and the other half choose lam
  fixed    : one ef for all new tenants, the smallest passing the same risk test on the logged tenants (the rival to beat)
  borrowed : the version 4 rule on the new tenant alone;  ef 320 : known only from earlier results;  oracle : smallest ef that meets
Index K (after the last ef) is the exact half precision scan, recall 1.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from . import calib_policy as cp, config

ALPHA, EPS, N_PROBE, MIN_Q = 0.05, 0.002, 50, 50
LAM = np.linspace(-3, 8, 111)
TARGETS = (0.95, 0.98)
TOL = 1e-9


def ridge(F, y):
    A = np.concatenate([F, np.ones((*F.shape[:2], 1))], -1)
    return np.einsum("ikp,ikq->ipq", A, A), np.einsum("ikp,ik->ip", A, y), A


def solve(G, h):
    return np.linalg.solve(G + 1e-3 * np.eye(G.shape[-1]), h)


def picks(P, g):
    """tenants x lam -> index of the smallest ef whose shifted predicted miss rate is within the target."""
    S = (P[:, :, None] + LAM) <= np.log(1 - g + EPS)
    return np.where(S.any(1), S.argmax(1), P.shape[1])


def safest(miss, alpha=ALPHA):
    """First column whose corrected miss share is within alpha; the last column if none is."""
    ok = (miss.sum(0) + 1) / (len(miss) + 1) <= alpha
    return int(np.argmax(ok)) if ok.any() else miss.shape[1] - 1


def load(folder, run):
    cp.DIR = folder
    M, size, efs = cp.matrices(run)
    x = pd.read_csv(config.subdir("results", folder) / run / "latency.csv").groupby(["tenant", "ef"]).ms.median().unstack()
    T = [t for t in size.index if len(M.get((t, "own_eval"), ())) >= MIN_Q and len(M.get((t, "own_cal"), ())) >= MIN_Q]
    return M, size, list(efs), T, np.array([np.append(x.loc[t, efs], x.loc[t, 0]) for t in T])


def one(job):
    folder, run, n_log, draws, seed, by_size = job
    M, size, efs, T, L = load(folder, run)
    rng, n, K, rows = np.random.default_rng(seed), len(T), len(efs), []
    E = np.array([np.append(M[t, "own_eval"].mean(0), 1) for t in T])
    C = np.array([np.append(M[t, "own_cal"].mean(0), 1) for t in T])
    order = np.argsort([size[t] for t in T], kind='stable')
    if n_log >= (n // 2 if by_size else n):
        return pd.DataFrame()
    has_gen = all((t, "generated") in M for t in T)
    for d in range(draws):
        sb = {t: cp.sub(M[t, "borrowed"], N_PROBE, rng) for t in T}
        pr = lambda v: np.log(1 - v + EPS)
        F = np.stack([pr(np.array([sb[t].mean(0) for t in T])), pr(np.array([cp.sub(M[t, "stored"], N_PROBE, rng).mean(0) for t in T])),
                      np.tile(np.log(efs), (n, 1))], -1)
        perm = rng.permutation(n)
        tr, te = perm[:n_log], perm[n_log:]
        if by_size:                                                         # H44: logs from the smaller half, new = the larger half
            tr, te = rng.permutation(order[:n // 2])[:n_log], order[n // 2:]
        G, h, A = ridge(F, pr(C[:, :K]))
        loo = np.stack([A[i] @ solve(G[tr].sum(0) - G[i], h[tr].sum(0) - h[i]) for i in tr])
        P = A[te] @ solve(G[tr].sum(0), h[tr].sum(0))
        a, b = tr[:n_log // 2], tr[n_log // 2:]
        Ps = A @ solve(G[a].sum(0), h[a].sum(0))
        for g in TARGETS:
            low = C < g - TOL
            ch = {"fixed": np.full(len(te), safest(low[tr])), "ef 320": np.full(len(te), efs.index(320)),
                  "oracle": np.argmax(E[te] >= g - TOL, 1), "borrowed": np.array([cp.choose(sb[T[i]], g, rng) for i in te])}
            lam = safest(np.take_along_axis(low[tr], picks(loo, g), 1))
            ch["transfer"] = picks(P, g)[:, lam]
            lam = safest(np.take_along_axis(low[b], picks(Ps[b], g), 1))
            ch["split"] = picks(Ps[te], g)[:, lam]
            for s in (["stored"] + ["generated"] * has_gen):
                ch[s] = np.array([cp.choose(cp.sub(M[T[i], s], N_PROBE, rng), g, rng) for i in te])
            for name, k in ch.items():
                rows += [(T[i], g, name, float(E[i, j] >= g - TOL), L[i, j], j == K) for i, j in zip(te, k)]
    D = pd.DataFrame(rows, columns=["tenant", "target", "policy", "met", "ms", "exact"])
    D = D.groupby(["tenant", "target", "policy"]).mean().reset_index()
    return D.assign(run=run, n_log=n_log, size=D.tenant.map(size))


def model_of(folder, run):
    import json
    return json.loads((config.subdir("results", folder) / run / "manifest.json").read_text())["args"]["model"]


def ci(v, rng, B=4000):
    b = v[rng.integers(0, len(v), (B, len(v)))].mean(1)
    return f"{v.mean():.3f} [{np.percentile(b, 2.5):.3f}, {np.percentile(b, 97.5):.3f}]"


def report(D):
    rng, out = np.random.default_rng(52), []
    D = D.groupby(["model", "target", "n_log", "policy", "tenant"])[["met", "ms", "exact"]].mean().reset_index()   # runs share tenants
    for (m, g, n), x in D.groupby(["model", "target", "n_log"]):
        W = {c: x.pivot(index="tenant", columns="policy", values=c) for c in ("met", "ms", "exact")}
        out += [f"\n## {m}, target {g}, {n} logged tenants ({len(W['met'])} tenants)", "",
                "| policy | share meeting target | mean ms | time / transfer | exact |", "|---|---|---|---|---|"]
        for p in W["met"].columns:
            a, b = W["ms"][p].to_numpy(), W["ms"]["transfer"].to_numpy()
            i = rng.integers(0, len(a), (4000, len(a)))
            r = a[i].mean(1) / b[i].mean(1)
            out.append(f"| {p} | {ci(W['met'][p].to_numpy(), rng)} | {a.mean():.3f} | {a.mean() / b.mean():.2f} "
                       f"[{np.percentile(r, 2.5):.2f}, {np.percentile(r, 97.5):.2f}] | {W['exact'][p].mean():.3f} |")
    s = D.groupby(["n_log", "policy", "model", "target"])[["met", "ms"]].mean().groupby(["n_log", "policy"])
    out += ["", "## Over all cases", "", s.agg(met=("met", "mean"), worst=("met", "min"), ms=("ms", "mean")).round(3).to_string()]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--runs", default="", help="default: every run in the folder with latency.csv")
    ap.add_argument("--n-log", default="20,40")
    ap.add_argument("--draws", type=int, default=200)
    ap.add_argument("--by-size", action="store_true", help="logged tenants from the smaller half, new tenants = the larger half")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    root = config.subdir("results", a.dir)
    runs = a.runs.split(",") if a.runs else sorted(p.parent.name for p in root.glob("*/latency.csv"))
    jobs = [(a.dir, r, int(n), a.draws, 5200 + i, a.by_size) for i, r in enumerate(runs) for n in a.n_log.split(",")]
    with ProcessPoolExecutor(8) as ex:
        D = pd.concat(ex.map(one, jobs), ignore_index=True)
    D["model"] = D.run.map({r: model_of(a.dir, r) for r in runs})
    out = config.subdir("results", "transfer")
    D.to_csv(out / f"{a.out}.csv", index=False)
    text = f"# {a.out}: {a.dir}, runs {', '.join(runs)}, {a.draws} draws\n" + report(D)
    (out / f"{a.out}.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
