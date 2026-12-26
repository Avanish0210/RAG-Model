"""E55: many users at once. Throughput and latency of the search settings on the web hosts, one table and HNSW index per host.

    python -m ragbench.calib_load choose                               # settings per host from the seed 1 runs of E52 -> results/calib_load/settings.csv
    python -m ragbench.calib_load run --model M --query-variant V      # builds all hosts, checks recall, then pgbench inside the container

E58 adds generated questions: choose-gen writes settings_gen.csv (one draw of 50 generated questions per host), run --gen adds the arms gen95 and gen98 -> results/calib_load_gen

One transaction: pick a random (host, evaluation query) pair, read the host's ef_search, SET it, search. Every host is equally likely, 50 queries each.
All arms send the same statements, so they differ only in the value of ef_search. Closed loop: every client sends its next search at once.
  ef40, ef320: fixed;  one95, one98: the value most often learned from 40 logged hosts (5,000 random groups);  bor95, bor98: borrowed queries, one draw per host
"""
import argparse
import datetime
import io
import json
import random
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import psycopg

from . import calib, calib_ms, calib_policy as cp, calib_se, config
from .c3_load import dexec
from .paper_figures_v2 import MODELS, runs
from .transfer import N_PROBE, TARGETS, TOL, load, model_of, safest

OUT, SCHEMA, PER_HOST = config.subdir("results", "calib_load"), "cload", 50
ARMS = ["ef40", "one95", "one98", "bor95", "bor98", "ef320"]


def choose():
    rng, out = np.random.default_rng(55), []
    for m in MODELS:
        run = runs("calib_ms", m)[0]
        M, size, efs, T, L = load("calib_ms", run)
        assert len(T) == 130
        C = np.array([np.append(M[t, "own_cal"].mean(0), 1) for t in T])
        d = pd.DataFrame({"model": model_of("calib_ms", run), "run": run, "tenant": T, "size": [size[t] for t in T], "ef40": 40, "ef320": 320})
        for g in TARGETS:
            low, tag = C < g - TOL, round(100 * g)
            k = pd.Series([safest(low[rng.permutation(len(T))[:40]]) for _ in range(5000)]).value_counts(normalize=True)
            assert k.index[0] < len(efs)
            b = np.array([cp.choose(cp.sub(M[t, "borrowed"], N_PROBE, rng), g, rng) for t in T])
            d[f"one{tag}"], d[f"bor{tag}"] = efs[k.index[0]], [(efs + [640])[i] for i in b]
            print(m, g, "learned ef: share of groups", {(efs + ["exact"])[i]: round(v, 3) for i, v in k.items()},
                  "| borrowed: mean ef", round(d[f"bor{tag}"].mean()), "exact scan chosen for", int((b == len(efs)).sum()), "hosts (run with ef 640)")
        out.append(d)
    pd.concat(out).to_csv(OUT / "settings.csv", index=False)


def choose_gen():
    rng, S = np.random.default_rng(58), pd.read_csv(OUT / "settings.csv")
    for m in MODELS:
        run = runs("calib_ms", m)[0]
        M, size, efs, T, L = load("calib_ms", run)
        k = S.run == run
        assert list(S[k].tenant) == list(T)
        for g in TARGETS:
            b = np.array([cp.choose(cp.sub(M[t, "generated"], N_PROBE, rng), g, rng) for t in T])
            S.loc[k, f"gen{round(100 * g)}"] = [(efs + [640])[i] for i in b]
            print(m, g, "generated: mean ef", round(S.loc[k, f"gen{round(100 * g)}"].mean()), "exact scan chosen for", int((b == len(efs)).sum()), "hosts (run with ef 640)")
    S.to_csv(OUT / "settings_gen.csv", index=False)


def cell(arm, clients, seconds, warmup, tag):
    d = f"/tmp/cload/{tag}"
    script = (f"\\set i random(1, :n)\nSELECT t, j, {arm} AS ef FROM {SCHEMA}.pick WHERE i = :i \\gset\nSET hnsw.ef_search = :ef;\n"
              f"SELECT i FROM {SCHEMA}.t:t ORDER BY emb <=> (SELECT emb FROM {SCHEMA}.q:t WHERE src = 'own_eval' AND j = :j) LIMIT 10;\n")
    dexec(["sh", "-c", f"rm -rf {d} && mkdir -p {d} && cat > {d}/s.sql"], stdin=script)
    env = {"PGOPTIONS": "-c enable_seqscan=off"}                    # as in calib.timing
    base = ["pgbench", "-n", "-U", "postgres", "-d", "rag_database", "-c", str(clients), "-j", str(min(clients, 8)), "-D", f"n={cell.n}", "-f", f"{d}/s.sql"]
    dexec(base + ["-T", str(warmup)], env=env)
    o = dexec(base + ["-T", str(seconds), "--log", f"--log-prefix={d}/r"], env=env)
    x = pd.read_csv(io.StringIO(dexec(["sh", "-c", f"cat {d}/r.*"])), sep=" ", header=None).iloc[:, 2] / 1000
    dexec(["sh", "-c", f"rm -rf {d}"])
    assert "number of failed transactions: 0 " in o, o
    tps = float(next(l for l in o.splitlines() if l.startswith("tps")).split()[2])
    return dict(arm=arm, clients=clients, n=len(x), tps=tps, mean=x.mean(), p50=x.quantile(.5), p95=x.quantile(.95), p99=x.quantile(.99))


def run(a):
    t0 = time.time()
    S = pd.read_csv(OUT / ("settings_gen.csv" if a.gen else "settings.csv"))
    ARMS = globals()["ARMS"] + (["gen95", "gen98"] if a.gen else [])
    S = S[S.model == a.model].set_index("tenant")
    calib_se.NAME, calib_se.ROOT = "msmarco_sites", calib_ms.ROOT
    ids, mat, qids, qmat = calib_se.load(a)
    site, qsite = (np.array([x.rsplit("/", 1)[0] for x in v]) for v in (ids, qids))
    names = sorted(set(site))
    ev = pd.read_csv(config.subdir("results", "calib_ms") / S.run.iloc[0] / "recall.csv", usecols=["tenant", "source", "qid"])
    ev = ev[ev.source == "own_eval"].drop_duplicates()
    pos, ten = {q: i for i, q in enumerate(qids)}, list(S.index)[:: (len(S) // a.max_tenants if a.max_tenants else 1)]
    X, srcs = {}, {}
    for t in ten:
        i = [pos[q] for q in ev[ev.tenant == t].qid]
        assert len(i) >= PER_HOST and set(qsite[i]) == {names[t]} and (site == names[t]).sum() == S.loc[t, "size"]
        X[t], srcs[t] = mat[site == names[t]], {"own_eval": (qmat[i], None, None)}
    calib.S = SCHEMA
    with psycopg.connect(config.PG_DSN, autocommit=True) as c:
        c.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
        c.execute(f"CREATE SCHEMA {SCHEMA}")
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda t: calib.build(config.PG_DSN, t, X[t], srcs[t], 1000), ten))
    with ThreadPoolExecutor(6) as ex:                               # recall on these indexes; this also warms the page cache
        rec = dict(zip(ten, ex.map(lambda t: calib.recall(config.PG_DSN, t, srcs[t]), ten)))
    R = pd.DataFrame([(t, ef, v) for t in ten for (_, _, ef), v in rec[t].items()], columns=["tenant", "ef", "r"]).groupby(["tenant", "ef"]).r.mean()
    P = [(t, j) for t in ten for j in range(PER_HOST)]
    with psycopg.connect(config.PG_DSN, autocommit=True) as c:
        c.execute(f"CREATE TABLE {SCHEMA}.pick (i int PRIMARY KEY, t int, j int, {', '.join(x + ' int' for x in ARMS)})")
        with c.cursor().copy(f"COPY {SCHEMA}.pick FROM STDIN") as cpy:
            for i, (t, j) in enumerate(P, 1):
                cpy.write_row((i, t, j, *(int(S.loc[t, x]) for x in ARMS)))
        c.execute(f"ANALYZE {SCHEMA}.pick")
        c.execute("SET enable_seqscan=off")
        for t in ten:                                               # every search uses its index and no JIT, also at the highest setting
            c.execute(f"SET hnsw.ef_search={int(S.loc[t, ARMS].max())}")
            e = json.dumps(c.execute(f"EXPLAIN (ANALYZE, TIMING OFF, FORMAT JSON) SELECT i FROM {SCHEMA}.t{t} ORDER BY emb <=> (SELECT emb FROM {SCHEMA}.q{t} "
                                     "WHERE src='own_eval' AND j=0) LIMIT 10").fetchone()[0])
            assert f"t{t}_hnsw" in e and '"JIT"' not in e, e
        gb = c.execute(f"SELECT sum(pg_total_relation_size(c.oid)) / 1e9 FROM pg_class c WHERE relnamespace = '{SCHEMA}'::regnamespace AND relkind = 'r'").fetchone()[0]
    out = config.subdir("results", "calib_load" + ("_smoke" if a.max_tenants else "_gen" if a.gen else ""), datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    R.reset_index().to_csv(out / "recall.csv", index=False)
    met = {x: {str(g): float(np.mean([R[t, S.loc[t, x]] >= g - TOL for t in ten])) for g in TARGETS} for x in ARMS}
    cell.n, rows, order = len(P), [], []
    for r in range(a.reps):
        b = [(x, k) for k in a.clients for x in ARMS]
        random.Random(100 * a.seed + r).shuffle(b)
        order += [(r, *y) for y in b]
    man = {"args": vars(a), "commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), "tenants": len(ten), "run_of_settings": S.run.iloc[0],
           "size_gb": float(gb), "met": met, "mean_ef": S.loc[ten, ARMS].mean().to_dict(), "order": order, "pgbench": dexec(["pgbench", "--version"]).strip()}
    (out / "manifest.json").write_text(json.dumps(man, indent=1))
    print(f"ready {time.time() - t0:.0f}s, {gb:.1f} GB, met {met}", flush=True)
    for i, (r, x, k) in enumerate(order):
        rows.append({"rep": r, "pos": i, **cell(x, k, a.seconds, a.warmup, f"c{i}")})
        pd.DataFrame(rows).to_csv(out / "cells.csv", index=False)
    with psycopg.connect(config.PG_DSN, autocommit=True) as c:
        c.execute(f"DROP SCHEMA {SCHEMA} CASCADE")
    print(f"done {time.time() - t0:.0f}s -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["choose", "choose-gen", "run"])
    ap.add_argument("--model")
    ap.add_argument("--query-variant")
    ap.add_argument("--gen", action="store_true")
    ap.add_argument("--clients", type=lambda s: [int(x) for x in s.split(",")], default=[1, 8, 16, 32])
    ap.add_argument("--seconds", type=int, default=15)
    ap.add_argument("--warmup", type=int, default=3)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--max-tenants", type=int, default=0, help="smoke runs only")
    a = ap.parse_args()
    {"choose": choose, "choose-gen": choose_gen, "run": lambda: run(a)}[a.step]()
