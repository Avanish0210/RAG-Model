"""E50: what one complete calibration with borrowed queries costs, measured end to end on the Stack Exchange sites.

    python -m ragbench.calib_cost --model M --query-variant V      -> results/calib_cost/<stamp>/cost.csv

Per tenant, one after another, over one connection: exact top 10 of 50 borrowed queries (full-precision scan in PostgreSQL), then
the same 50 queries at every ef_search step. Client wall time per part. No untimed warm-up: an operator would not do one.
"""
import argparse
import csv
import datetime
import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import psycopg

from . import calib, calib_policy, calib_se, config

N = 50


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--query-variant", default="plain")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    ids, mat, qids, qmat = calib_se.load(a)
    site, qsite = (np.array([x.rsplit("/", 1)[0] for x in v]) for v in (ids, qids))
    names, rng, S = sorted(set(site)), np.random.default_rng(5000 + a.seed), calib.S
    src = {t: {"borrowed": (qmat[rng.choice(np.flatnonzero(qsite != s), N, replace=False)], None, None)} for t, s in enumerate(names)}
    X = {t: mat[site == s] for t, s in enumerate(names)}
    with psycopg.connect(config.PG_DSN, autocommit=True) as c:
        c.execute(f"DROP SCHEMA IF EXISTS {S} CASCADE")
        c.execute(f"CREATE SCHEMA {S}")
    with ThreadPoolExecutor(4) as ex:
        build = list(ex.map(lambda t: calib.build(config.PG_DSN, t, X[t], src[t], calib_se.TAU), X))
    rows = []
    with psycopg.connect(config.PG_DSN, autocommit=True, prepare_threshold=None) as c:
        t_all = time.perf_counter()
        for t in rng.permutation(len(names)):
            t, tm = int(t), {}
            def ask(order, setup):
                for s in setup:
                    c.execute(s)
                t0 = time.perf_counter()
                r = c.execute(f"SELECT q.j, array_agg(r.i) FROM {S}.q{t} q CROSS JOIN LATERAL (SELECT i FROM {S}.t{t} ORDER BY {order} LIMIT 10) r GROUP BY 1").fetchall()
                return time.perf_counter() - t0, {j: set(x) for j, x in r}
            tm["exact"], truth = ask("(emb <=> q.emb) + 0", ["SET enable_seqscan=on", "SET jit=off"])
            M = np.zeros((N, len(calib.EFS)))
            for k, ef in enumerate(calib.EFS):
                tm[ef], got = ask("emb <=> q.emb", ["SET enable_seqscan=off", f"SET hnsw.ef_search={ef}"])
                M[:, k] = [len(got[j] & truth[j]) / 10 for j in range(N)]
            pick = {g: calib_policy.choose(M, g, rng) for g in (0.95, 0.98)}
            rows.append([t, len(X[t]), build[t], tm["exact"], *[tm[e] for e in calib.EFS], pick[0.95], pick[0.98]])
        wall = time.perf_counter() - t_all
        c.execute(f"DROP SCHEMA {S} CASCADE")
    out = config.subdir("results", "calib_cost", datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    head = ["tenant", "tenant_size", "index_build_s", "exact_s", *[f"ef{e}_s" for e in calib.EFS], "pick95", "pick98"]
    with open(out / "cost.csv", "w", newline="") as f:
        csv.writer(f).writerows([head, *rows])
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    (out / "manifest.json").write_text(json.dumps({"args": vars(a), "commit": commit, "wall_s": wall, "n_queries": N, "efs": calib.EFS}, indent=2))
    r = np.array([x[1:12] for x in rows], float)
    full = r[:, 2:].sum(1)
    print(f"{a.model}: all {len(rows)} sites {wall:.1f} s wall; per site median {np.median(full):.2f} s, max {full.max():.2f} s; exact part {r[:, 2].sum() / full.sum():.0%}; "
          f"index build (4 at a time) sum {r[:, 1].sum():.0f} s -> {out}")


if __name__ == "__main__":
    main()
