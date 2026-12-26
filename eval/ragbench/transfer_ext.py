"""E53: where a setting learned from tenants with a log stops working. Methods and constants are those of ragbench.transfer.

    python -m ragbench.transfer_ext      -> results/transfer/ext_shift.csv, ext_guard.csv, ext.md

shift : 40 logged tenants of a source (corpus, model); the learned fixed ef and the regression are used on tenants of another
        corpus with the same model, or on the other tenants of the same corpus with another model.
guard : random split and size split. Tenants larger than the largest logged tenant get borrowed queries, the others the learned value.
        "size input" adds log(tenant size) to the regression.
"""


import numpy as np
import pandas as pd

from . import calib_policy as cp, config
from .paper_figures_v2 import runs
from .transfer import EPS, N_PROBE, TARGETS, TOL, load, picks, ridge, safest, solve

DRAWS, N_LOG = 200, 40
CORPORA = {"sites": "calib_se", "hosts": "calib_ms"}
MODELS = ("arctic", "nomic", "marco")
OUT = config.subdir("results", "transfer")
pr = lambda v: np.log(1 - v + EPS)


def first_run(c, m):
    """First repetition of each case."""
    return runs(CORPORA[c], m)[0]


class Case:
    def __init__(self, c, m):
        self.M, self.size, self.efs, self.T, self.L = load(CORPORA[c], first_run(c, m))
        self.E = np.array([np.append(self.M[t, "own_eval"].mean(0), 1) for t in self.T])
        self.C = np.array([np.append(self.M[t, "own_cal"].mean(0), 1) for t in self.T])
        self.n = np.array([self.size[t] for t in self.T])

    def probe(self, rng):
        n = len(self.T)
        self.sb = [cp.sub(self.M[t, "borrowed"], N_PROBE, rng) for t in self.T]
        st = [cp.sub(self.M[t, "stored"], N_PROBE, rng).mean(0) for t in self.T]
        self.F = np.stack([pr(np.array([x.mean(0) for x in self.sb])), pr(np.array(st)), np.tile(np.log(self.efs), (n, 1)),
                           np.tile(np.log(self.n)[:, None], (1, len(self.efs)))], -1)


def learn(S, tr, D, te, g, k):
    """Regression on the first k inputs from logged tenants tr of S, applied to te of D; and the learned fixed ef."""
    K = len(S.efs)
    G, h, A = ridge(S.F[..., :k], pr(S.C[:, :K]))
    loo = np.stack([A[i] @ solve(G[tr].sum(0) - G[i], h[tr].sum(0) - h[i]) for i in tr])
    low = S.C[tr] < g - TOL
    lam = safest(np.take_along_axis(low, picks(loo, g), 1))
    B = np.concatenate([D.F[te][..., :k], np.ones((len(te), K, 1))], -1)
    return picks(B @ solve(G[tr].sum(0), h[tr].sum(0)), g)[:, lam], np.full(len(te), safest(low))


def add(rows, key, D, te, k):
    rows += [(*key, D.T[i], float(D.E[i, j] >= key[-2] - TOL), D.L[i, j]) for i, j in zip(te, k)]


def main():
    X, rng = {(c, m): Case(c, m) for c in CORPORA for m in MODELS}, np.random.default_rng(53)
    shift, guard = [], []
    for d in range(DRAWS):
        for x in X.values():
            x.probe(rng)
        P = {(c, len(X[c, MODELS[0]].T)): rng.permutation(len(X[c, MODELS[0]].T)) for c in CORPORA}
        P = {c: p for (c, _), p in P.items()}
        for (c, m), S in X.items():
            tr, te = P[c][:N_LOG], P[c][N_LOG:]
            o = next(x for x in CORPORA if x != c)
            for kind, dc, dm in [("none", c, m), ("corpus", o, m)] + [("model", c, y) for y in MODELS if y != m]:
                D = X[dc, dm]
                to = np.arange(len(D.T)) if kind == "corpus" else te
                for g in TARGETS:
                    a, b = learn(S, tr, D, to, g, 3)
                    add(shift, (kind, c, m, dc, dm, g, "transfer"), D, to, a)
                    add(shift, (kind, c, m, dc, dm, g, "fixed"), D, to, b)
            order = np.argsort(S.n, kind="stable")
            half = len(order) // 2
            for split, a, b in (("random", tr, te), ("size", rng.permutation(order[:half])[:N_LOG], order[half:])):
                big = S.n[b] > S.n[a].max()
                for g in TARGETS:
                    t3, fx = learn(S, a, S, b, g, 3)
                    t4, _ = learn(S, a, S, b, g, 4)
                    bo = np.array([cp.choose(S.sb[i], g, rng) for i in b])
                    for name, k in {"transfer": t3, "size input": t4, "fixed": fx, "borrowed": bo, "guarded fixed": np.where(big, bo, fx),
                                    "guarded transfer": np.where(big, bo, t3), "ef 320": np.full(len(b), S.efs.index(320))}.items():
                        add(guard, (split, c, m, g, name), S, b, k)
    a = pd.DataFrame(shift, columns="shift src_corpus src_model corpus model target policy tenant met ms".split())
    b = pd.DataFrame(guard, columns="split corpus model target policy tenant met ms".split())
    a = a.groupby(list(a.columns[:-2]))[["met", "ms"]].mean().reset_index()
    b = b.groupby(list(b.columns[:-2]))[["met", "ms"]].mean().reset_index()
    a.to_csv(OUT / "ext_shift.csv", index=False)
    b.to_csv(OUT / "ext_guard.csv", index=False)
    L = [f"# E53: shift map and guard ({N_LOG} logged tenants, {DRAWS} draws, first repetition of each case)", ""]
    ca = a.groupby(["shift", "src_corpus", "src_model", "corpus", "model", "target", "policy"])[["met", "ms"]].mean().reset_index()
    cb = b.groupby(["split", "corpus", "model", "target", "policy"])[["met", "ms"]].mean().reset_index()
    f = lambda d, by: d.groupby(by).agg(mean=("met", "mean"), worst=("met", "min"), ok=("met", lambda v: (v >= .95).sum()), n=("met", "size"), ms=("ms", "mean")).round(3).to_string()
    L += ["## Shift", "", f(ca, ["shift", "src_corpus", "corpus", "policy"]), "", ca.pivot_table(index=["shift", "src_corpus", "src_model", "corpus", "model", "target"], columns="policy", values="met").round(3).to_string(),
          "", "## Guard", "", f(cb, ["split", "corpus", "policy"]), "", cb.pivot_table(index=["split", "corpus", "model", "target"], columns="policy", values="met").round(3).to_string(),
          "", cb.pivot_table(index=["split", "corpus", "model", "target"], columns="policy", values="ms").round(3).to_string()]
    (OUT / "ext.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
