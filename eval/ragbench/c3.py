"""C3: tenant-filtered vector search on pgvector (pre-registered in docs/research_log.md, entry E2).

    python -m ragbench.c3 --datasets scifact,nfcorpus,arguana,scidocs --tenants 200 --zipf 1.0 --seed 1

Pooled corpus (ids "<dataset>/<id>") -> Zipf tenants (ragbench.tenants) -> table <schema>.docs in Postgres.
Ground truth = exact top-10 inside the tenant, computed in numpy (independent of Postgres). Every strategy returns the
top-10 inside the querying tenant; we record recall@10 vs ground truth, rows returned, nDCG@10 (own-tenant queries
only, original qrels), the plan Postgres used, and SERVER-side latency (planning + execution time from
EXPLAIN (ANALYZE, TIMING OFF)). Client-side wall time is not used: on this Windows/WSL Docker setup any request over
~4 KB (a 768-d vector literal is ~9 KB) costs a flat ~44 ms in the port relay, which would swamp the differences.

Only the schema given by --schema (default `c3`) is created/dropped. Server-side prepared statements are disabled so
every query gets a custom plan (generic plans would change what the planner picks).
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import json
import re
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from . import config, datasets, manifest, metrics, tenants
from .embed import _slug, embed_corpus_cached
from .run_baselines import make_embedder

K = 10

# name -> (session settings, query form). Query forms:
#   exact   : "+ 0" on the distance stops the HNSW index from serving ORDER BY -> B-tree on tenant + sort
#   index   : "tenant + 0" stops the B-tree; seq scans off -> HNSW index scan with the tenant filter applied on top
#   planner : plain query, Postgres decides
STRATEGIES = {
    "exact": ({}, "exact"),
    "hnsw_off_ef40": ({"hnsw.iterative_scan": "off", "hnsw.ef_search": "40"}, "index"),
    "hnsw_off_ef200": ({"hnsw.iterative_scan": "off", "hnsw.ef_search": "200"}, "index"),
    "hnsw_strict_ef40": ({"hnsw.iterative_scan": "strict_order", "hnsw.ef_search": "40"}, "index"),
    "hnsw_strict_ef100": ({"hnsw.iterative_scan": "strict_order", "hnsw.ef_search": "100"}, "index"),
    "hnsw_strict_ef200": ({"hnsw.iterative_scan": "strict_order", "hnsw.ef_search": "200"}, "index"),
    "hnsw_relaxed_ef40": ({"hnsw.iterative_scan": "relaxed_order", "hnsw.ef_search": "40"}, "index"),
    "hnsw_strict_ef40_mst100k": ({"hnsw.iterative_scan": "strict_order", "hnsw.ef_search": "40",
                                  "hnsw.max_scan_tuples": "100000"}, "index"),
    # EXPLORATORY (added 2026-12-22 after tuning, not pre-registered): is iterative scan capped by memory
    # (work_mem 4 MB x scan_mem_multiplier) rather than by max_scan_tuples? Reported separately.
    "x_hnsw_strict_ef40_mst100k_mem8": ({"hnsw.iterative_scan": "strict_order", "hnsw.ef_search": "40",
                                         "hnsw.max_scan_tuples": "100000", "hnsw.scan_mem_multiplier": "8"}, "index"),
    "planner_default": ({}, "planner"),
    "planner_iter_off": ({"hnsw.iterative_scan": "off"}, "planner"),
    # LIST partition per tenant (pgvector README's advice for many tenants); HNSW only on partitions >= tau docs
    # EXPLORATORY (added 2026-12-23, after the main runs): exact scan ordered by a half-precision copy of the vectors
    # (suggested by Singhal 2026, zenodo 10.5281/zenodo.24286318); recall vs full-precision exact.
    "x_exact_halfvec": ({}, "exact_half"),
    # Planned in E2, first run 2026-12-23: per-tenant PARTIAL HNSW indexes (WHERE tenant = t) on one table,
    # for tenants with >= tau docs; smaller tenants fall back to the B-tree + exact sort.
    "partial_default": ({}, "partial"),
    "partial_forced": ({"enable_seqscan": "off", "enable_bitmapscan": "off"}, "partial"),
    "partition_default": ({}, "partition"),
    "partition_forced": ({"enable_seqscan": "off", "enable_bitmapscan": "off"}, "partition"),
}
FORCE_INDEX = {"enable_seqscan": "off", "enable_bitmapscan": "off"}


def vec_literal(v: np.ndarray) -> str:
    return "[" + ",".join(f"{x:.7g}" for x in v) + "]"


def sql_for(form: str, schema: str) -> str:
    if form == "partial":
        return f"SELECT id, emb <=> %(q)s::vector FROM {schema}.docs_pi WHERE tenant = %(t)s ORDER BY emb <=> %(q)s::vector LIMIT {K}"
    if form == "exact_half":
        return (f"SELECT id, emb <=> %(q)s::vector FROM (SELECT id, emb FROM {schema}.docs WHERE tenant = %(t)s "
                f"ORDER BY (emb_h <=> %(q)s::halfvec) + 0 LIMIT {K}) s")
    if form == "partition":
        return f"SELECT id, emb <=> %(q)s::vector FROM {schema}.docs_p WHERE tenant = %(t)s ORDER BY emb <=> %(q)s::vector LIMIT {K}"
    if form == "exact":
        return f"SELECT id, emb <=> %(q)s::vector FROM {schema}.docs WHERE tenant = %(t)s ORDER BY (emb <=> %(q)s::vector) + 0 LIMIT {K}"
    if form == "index":
        return f"SELECT id, emb <=> %(q)s::vector FROM {schema}.docs WHERE tenant + 0 = %(t)s ORDER BY emb <=> %(q)s::vector LIMIT {K}"
    return f"SELECT id, emb <=> %(q)s::vector FROM {schema}.docs WHERE tenant = %(t)s ORDER BY emb <=> %(q)s::vector LIMIT {K}"


# ---------------------------------------------------------------- data

def query_role(name: str, split: str, qid: str, has_tune_split: bool) -> str | None:
    """'tune' or 'report'. Tuning uses dev (else train) queries; a dataset with only a test split gives a fixed
    30% of its test queries (by hash) to tuning, and those are never reported."""
    if split in ("dev", "train"):
        return "tune"
    if has_tune_split:
        return "report"
    h = int(hashlib.sha1(f"{name}/{qid}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return "tune" if h < 0.3 else "report"


def load_pooled(names: list[str], embedder_kind: str, model: str, max_queries_per_split: int = 1000,
                query_variant: str = "plain"):
    """Returns ids, doc matrix, qids, query matrix, qrels (all splits), role per query ('tune'/'report')."""
    root = config.subdir("datasets")
    ids, mats, qids, qtexts, qrels, role = [], [], [], [], {}, {}
    for name in names:
        splits = datasets.available_splits(name, root)
        tune_split = "dev" if "dev" in splits else "train" if "train" in splits else None
        ds = None
        for split in [x for x in (tune_split, "test") if x]:
            d = datasets.load(name, root, split)
            if ds is None:
                ds = d
                doc_ids = sorted(ds.corpus)
                texts = [ds.doc_text(x) for x in doc_ids]
                emb = make_embedder(embedder_kind, "plain", model, config.OLLAMA_URL)
                cache = config.subdir("cache", "emb", _slug(name), _slug(emb.model), "plain")
                mats.append(embed_corpus_cached(emb, doc_ids, texts, cache))
                ids += [f"{name}/{x}" for x in doc_ids]
            qs = sorted(d.queries)
            if max_queries_per_split and len(qs) > max_queries_per_split:      # fixed, seed-independent subsample
                qs = sorted(qs, key=lambda q: hashlib.sha1(f"{name}/{split}/{q}".encode()).hexdigest())[:max_queries_per_split]
            for q in qs:
                key = f"{name}/{q}"
                if key in role:
                    continue
                qids.append(key)
                qtexts.append(d.queries[q])
                qrels[key] = {f"{name}/{x}": sc for x, sc in d.qrels[q].items()}
                role[key] = query_role(name, split, q, tune_split is not None)
    emb = make_embedder(embedder_kind, query_variant, model, config.OLLAMA_URL)
    key = hashlib.sha1(("\n".join(qids) + emb.model + ("" if query_variant == "plain" else query_variant)).encode()).hexdigest()[:12]
    qcache = config.subdir("cache", "c3") / f"queries_{key}.npy"
    if qcache.exists():
        qmat = np.load(qcache)
    else:
        qmat = emb.embed(qtexts, "query")
        np.save(qcache, qmat)
    return ids, np.vstack(mats).astype(np.float32), qids, qmat.astype(np.float32), qrels, role


def exact_topk(mat: np.ndarray, members: np.ndarray, q: np.ndarray, k: int = K):
    """Cosine distance (vectors are unit-normalised) top-k inside `members` (row indices). Returns (rows, dists)."""
    d = 1.0 - mat[members] @ q
    kk = min(k, len(members))
    part = np.argpartition(d, kk - 1)[:kk]
    order = part[np.lexsort((members[part], d[part]))]
    return members[order], d[order]


def recall_vs_exact(got_dists: list[float], exact_dists: np.ndarray, tol: float = 1e-4) -> float:
    """Share of the exact top-k matched, by distance (robust to ties): results at or below the k-th exact distance."""
    if len(exact_dists) == 0:
        return 1.0
    kth = exact_dists[-1] + tol
    return min(sum(1 for d in got_dists if d <= kth), len(exact_dists)) / len(exact_dists)


# ---------------------------------------------------------------- postgres

def build_table(conn, schema: str, ids, mat, doc_t, m: int, efc: int, log=print, shared_hnsw: bool = True,
                halfvec: bool = False) -> dict:
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", schema) or schema in ("public", "bench"):
        raise ValueError("schema must be a simple lower-case identifier and not public/bench")
    dim = mat.shape[1]
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    conn.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
    conn.execute(f"CREATE SCHEMA {schema}")
    conn.execute(f"CREATE TABLE {schema}.docs (id text PRIMARY KEY, tenant int NOT NULL, emb vector({dim}) NOT NULL)")
    t0 = time.time()
    with conn.cursor() as cur, cur.copy(f"COPY {schema}.docs (id, tenant, emb) FROM STDIN") as cp:
        for i, d in enumerate(ids):
            cp.write_row((d, doc_t[d], vec_literal(mat[i])))
    log(f"  loaded {len(ids)} rows in {time.time() - t0:.0f}s")
    conn.execute(f"CREATE INDEX docs_tenant_idx ON {schema}.docs (tenant)")
    info = {"hnsw_m": m, "hnsw_ef_construction": efc}
    if halfvec:
        t0 = time.time()
        conn.execute(f"ALTER TABLE {schema}.docs ADD COLUMN emb_h halfvec({dim})")
        conn.execute(f"UPDATE {schema}.docs SET emb_h = emb::halfvec({dim})")
        conn.execute(f"VACUUM ANALYZE {schema}.docs")
        log(f"  halfvec column in {time.time() - t0:.0f}s")
    if not shared_hnsw:
        conn.execute(f"ANALYZE {schema}.docs")
        log("  shared HNSW skipped")
        return info
    t0 = time.time()
    conn.execute("SET maintenance_work_mem = '4GB'")
    conn.execute("SET max_parallel_maintenance_workers = 0")
    conn.execute(f"CREATE INDEX docs_hnsw_idx ON {schema}.docs USING hnsw (emb vector_cosine_ops) WITH (m = {m}, ef_construction = {efc})")
    build_s = time.time() - t0
    conn.execute(f"ANALYZE {schema}.docs")
    size = conn.execute(f"SELECT pg_relation_size('{schema}.docs_hnsw_idx')").fetchone()[0]
    log(f"  HNSW built in {build_s:.0f}s ({size / 1e6:.0f} MB)")
    return {**info, "hnsw_build_s": build_s, "hnsw_bytes": size}


def apply_settings(conn, settings: dict):
    conn.execute("RESET ALL")
    for k, v in settings.items():
        conn.execute(f"SET {k} = '{v}'")


def server_time(conn, sql: str, params: dict) -> tuple[float, str]:
    """(planning + execution ms, plan kind) from EXPLAIN ANALYZE without per-node timing."""
    j = conn.execute("EXPLAIN (ANALYZE, TIMING OFF, FORMAT JSON) " + sql, params).fetchone()[0][0]
    return j["Planning Time"] + j["Execution Time"], plan_kind(json.dumps(j["Plan"]))


def build_partitions(conn, schema: str, doc_t: dict, tau: int, m: int, efc: int, log=print) -> dict:
    """docs_p: LIST-partitioned copy of docs, one partition per tenant; HNSW on partitions with >= tau rows."""
    sizes: dict = defaultdict(int)
    for t in doc_t.values():
        sizes[t] += 1
    dim = conn.execute(f"SELECT vector_dims(emb) FROM {schema}.docs LIMIT 1").fetchone()[0]
    conn.execute(f"DROP TABLE IF EXISTS {schema}.docs_p CASCADE")
    conn.execute(f"CREATE TABLE {schema}.docs_p (id text, tenant int NOT NULL, emb vector({dim}) NOT NULL) PARTITION BY LIST (tenant)")
    for t in sorted(sizes):
        conn.execute(f"CREATE TABLE {schema}.docs_p_t{int(t)} PARTITION OF {schema}.docs_p FOR VALUES IN ({int(t)})")
    conn.execute(f"INSERT INTO {schema}.docs_p SELECT id, tenant, emb FROM {schema}.docs")
    t0, n_idx, nbytes = time.time(), 0, 0
    conn.execute("SET maintenance_work_mem = '4GB'")
    conn.execute("SET max_parallel_maintenance_workers = 0")
    for t in sorted(sizes):
        if sizes[t] >= tau:
            conn.execute(f"CREATE INDEX docs_p_t{int(t)}_hnsw ON {schema}.docs_p_t{int(t)} "
                         f"USING hnsw (emb vector_cosine_ops) WITH (m = {m}, ef_construction = {efc})")
            nbytes += conn.execute(f"SELECT pg_relation_size('{schema}.docs_p_t{int(t)}_hnsw')").fetchone()[0]
            n_idx += 1
    conn.execute(f"ANALYZE {schema}.docs_p")
    build_s = time.time() - t0
    log(f"  partitions: {len(sizes)}, HNSW on {n_idx} (tau={tau}) in {build_s:.0f}s ({nbytes / 1e6:.0f} MB)")
    return {"partition_tau": tau, "partition_hnsw_count": n_idx, "partition_hnsw_build_s": build_s,
            "partition_hnsw_bytes": nbytes}


def build_partial(conn, schema: str, doc_t: dict, tau: int, m: int, efc: int, log=print) -> dict:
    """docs_pi: plain copy of docs with a B-tree on tenant and a PARTIAL HNSW index (WHERE tenant = t) per tenant
    with >= tau rows. Same rows, same tau as the partitions, so the two layouts are directly comparable."""
    sizes: dict = defaultdict(int)
    for t in doc_t.values():
        sizes[t] += 1
    dim = conn.execute(f"SELECT vector_dims(emb) FROM {schema}.docs LIMIT 1").fetchone()[0]
    conn.execute(f"DROP TABLE IF EXISTS {schema}.docs_pi CASCADE")
    conn.execute(f"CREATE TABLE {schema}.docs_pi (id text, tenant int NOT NULL, emb vector({dim}) NOT NULL)")
    conn.execute(f"INSERT INTO {schema}.docs_pi SELECT id, tenant, emb FROM {schema}.docs")
    conn.execute(f"CREATE INDEX docs_pi_tenant_idx ON {schema}.docs_pi (tenant)")
    t0, n_idx, nbytes = time.time(), 0, 0
    conn.execute("SET maintenance_work_mem = '4GB'")
    conn.execute("SET max_parallel_maintenance_workers = 0")
    for t in sorted(sizes):
        if sizes[t] >= tau:
            conn.execute(f"CREATE INDEX docs_pi_t{int(t)}_hnsw ON {schema}.docs_pi USING hnsw (emb vector_cosine_ops) "
                         f"WITH (m = {m}, ef_construction = {efc}) WHERE tenant = {int(t)}")
            nbytes += conn.execute(f"SELECT pg_relation_size('{schema}.docs_pi_t{int(t)}_hnsw')").fetchone()[0]
            n_idx += 1
    conn.execute(f"ANALYZE {schema}.docs_pi")
    conn.execute("RESET ALL")
    build_s = time.time() - t0
    log(f"  partial indexes: HNSW on {n_idx} tenants (tau={tau}) in {build_s:.0f}s ({nbytes / 1e6:.0f} MB)")
    return {"partial_tau": tau, "partial_hnsw_count": n_idx, "partial_hnsw_build_s": build_s, "partial_hnsw_bytes": nbytes}


def plan_kind(txt: str) -> str:
    if "_hnsw" in txt:
        return "hnsw"
    if "tenant_idx" in txt:
        return "btree"
    if "Seq Scan" in txt:
        return "seq"
    return "other"


# ---------------------------------------------------------------- main

def run(args) -> Path:
    import psycopg
    names = [n.strip() for n in args.datasets.split(",") if n.strip()]
    ids, mat, qids, qmat, qrels, role = load_pooled(names, args.embedder, args.model, args.max_queries_per_split,
                                                    args.query_variant)
    if args.tenant_mode == "dataset":            # each source dataset is one tenant (topic-coherent tenants)
        order = {n: i for i, n in enumerate(names)}
        doc_t = {d: order[d.split("/", 1)[0]] for d in ids}
        q_t = {q: order[q.split("/", 1)[0]] for q in qids}
    else:
        doc_t, q_t = tenants.assign_tenants(ids, qrels, args.tenants, args.zipf, seed=args.seed)
    bucket = tenants.size_buckets(doc_t)
    t_rows: dict = defaultdict(list)
    for i, d in enumerate(ids):
        t_rows[doc_t[d]].append(i)
    t_rows = {t: np.array(r) for t, r in t_rows.items()}
    qidx = {q: i for i, q in enumerate(qids)}
    rng = np.random.default_rng(args.seed + 1000)
    use = sorted(q for q in q_t if role[q] == args.queries)          # tenant layout uses all queries' qrels
    jobs = [("own", q, q_t[q]) for q in use]                                              # nDCG + recall
    for t in sorted(t_rows):                                                              # recall in every tenant
        for q in rng.choice(use, size=args.probes, replace=False):
            jobs.append(("probe", str(q), t))
    if args.max_jobs:
        jobs = [jobs[i] for i in sorted(rng.choice(len(jobs), args.max_jobs, replace=False))]
    print(f"{len(ids)} docs, {len(t_rows)} tenants, {sum(j[0] == 'own' for j in jobs)} own-tenant + "
          f"{sum(j[0] == 'probe' for j in jobs)} probe queries")
    truth = {}
    for kind, q, t in jobs:
        truth[(q, t)] = exact_topk(mat, t_rows[t], qmat[qidx[q]])

    conn = psycopg.connect(args.pg_dsn, autocommit=True, prepare_threshold=None)
    pg_ver = conn.execute("SELECT version()").fetchone()[0]
    vec_ver = conn.execute("SELECT extversion FROM pg_extension WHERE extname='vector'").fetchone()
    strategies = [s.strip() for s in args.strategies.split(",")] if args.strategies else \
        [s for s in STRATEGIES if args.tau or STRATEGIES[s][1] not in ("partition", "partial")]
    forms = {STRATEGIES[s][1] for s in strategies}
    build = build_table(conn, args.schema, ids, mat, doc_t, args.m, args.efc,
                        shared_hnsw=bool(forms & {"index", "planner"}), halfvec="exact_half" in forms) \
        if not args.reuse_table else {}
    if args.tau and "partition" in forms:
        build.update(build_partitions(conn, args.schema, doc_t, args.tau, args.m, args.efc))
    if args.tau and "partial" in forms:
        build.update(build_partial(conn, args.schema, doc_t, args.tau, args.m, args.efc))
    rows = []
    for name in strategies:
        settings, form = STRATEGIES[name]
        apply_settings(conn, {**settings, **(FORCE_INDEX if form == "index" else {})})
        sql = sql_for(form, args.schema)
        qv = {q: vec_literal(qmat[qidx[q]]) for q in {j[1] for j in jobs}}
        for _ in range(args.warmup):                                                     # warm the caches
            for kind, q, t in jobs[: min(200, len(jobs))]:
                conn.execute(sql, {"q": qv[q], "t": int(t)}).fetchall()
        t0 = time.time()
        for kind, q, t in jobs:
            p = {"q": qv[q], "t": int(t)}
            res = conn.execute(sql, p).fetchall()
            timed = [server_time(conn, sql, p) for _ in range(args.reps)]
            lat = [x[0] for x in timed]
            ex_rows, ex_d = truth[(q, t)]
            r = {"strategy": name, "kind": kind, "qid": q, "tenant": int(t), "tenant_size": len(t_rows[int(t)]),
                 "bucket": bucket[int(t)], "returned": len(res),
                 "recall@10": recall_vs_exact([float(x[1]) for x in res], ex_d), "latency_ms": float(np.median(lat)), "plan": timed[-1][1]}
            if kind == "own":
                r["ndcg@10"] = metrics.ndcg_at_k({d: -float(s) for d, s in res}, qrels[q], K)
                r["ndcg@10_exact_np"] = metrics.ndcg_at_k({ids[i]: -float(s) for i, s in zip(ex_rows, ex_d)}, qrels[q], K)
            rows.append(r)
        plans = defaultdict(int)
        for r in rows:
            if r["strategy"] == name:
                plans[f"{r['bucket']}:{r['plan']}"] += 1
        print(f"  {name}: {time.time() - t0:.0f}s; plans {dict(sorted(plans.items()))}", flush=True)
    conn.execute("RESET ALL")

    # Reference (added 2026-12-23): unfiltered top-10 on the shared HNSW, to show the index itself is healthy.
    ref_rows = []
    if build.get("hnsw_build_s") is not None:
        sample = sorted({j[1] for j in jobs if j[0] == "own"})[:500]
        Q = np.stack([qmat[qidx[q]] for q in sample])
        gt = []
        for i in range(0, len(Q), 50):
            d = 1.0 - mat @ Q[i:i + 50].T                                 # (n_docs, batch)
            part = np.argpartition(d, K, axis=0)[:K]
            gt += [np.sort(d[part[:, j], j]) for j in range(d.shape[1])]
        sql_g = f"SELECT id, emb <=> %(q)s::vector FROM {args.schema}.docs ORDER BY emb <=> %(q)s::vector LIMIT {K}"
        for ef in (40, 200):
            apply_settings(conn, {"hnsw.ef_search": str(ef)})
            for q, ex_d in zip(sample, gt):
                pq = {"q": vec_literal(qmat[qidx[q]])}
                res = conn.execute(sql_g, pq).fetchall()
                lat, plan = server_time(conn, sql_g, pq)
                ref_rows.append({"ef_search": ef, "qid": q, "recall@10": recall_vs_exact([float(x[1]) for x in res], ex_d),
                                 "latency_ms": lat, "plan": plan})
            sel = [r for r in ref_rows if r["ef_search"] == ef]
            print(f"  reference unfiltered HNSW ef={ef}: recall@10 {np.mean([r['recall@10'] for r in sel]):.3f}, "
                  f"p50 {np.median([r['latency_ms'] for r in sel]):.2f} ms ({len(sel)} queries)", flush=True)
        conn.execute("RESET ALL")
    server = {k: conn.execute(f"SHOW {k}").fetchone()[0] for k in
              ("max_parallel_workers_per_gather", "work_mem", "shared_buffers", "jit", "effective_cache_size",
               "random_page_cost", "hnsw.ef_search", "hnsw.iterative_scan", "hnsw.max_scan_tuples")}

    out = config.subdir("results", "c3", datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    if ref_rows:
        with open(out / "reference_unfiltered.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(ref_rows[0]))
            w.writeheader()
            w.writerows(ref_rows)
    fields = ["strategy", "kind", "qid", "tenant", "tenant_size", "bucket", "returned", "recall@10", "ndcg@10",
              "ndcg@10_exact_np", "latency_ms", "plan"]
    with open(out / "per_query.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, restval="")
        w.writeheader()
        w.writerows(rows)
    meta = manifest.collect(vars(args), config.OLLAMA_URL if args.embedder == "ollama" else None, args.model)
    meta.update({"postgres": pg_ver, "pgvector": vec_ver[0] if vec_ver else None, "n_docs": len(ids),
                 "n_tenants": len(t_rows), "tenant_sizes": sorted((len(r) for r in t_rows.values()), reverse=True),
                 "build": build, "strategies": {s: STRATEGIES[s] for s in strategies}, "server_settings": server,
                 "latency_measured": "server side: EXPLAIN (ANALYZE, TIMING OFF) planning + execution time"})
    (out / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    md = summarize(rows)
    (out / "summary.md").write_text(md, encoding="utf-8")
    print(md)
    print(f"\nSaved to {out}")
    return out


BUCKETS = ["<0.1%", "0.1-1%", "1-10%", ">=10%"]


def summarize(rows: list[dict]) -> str:
    from .lifecycle.stats_lifecycle import cluster_ci
    data = [r for r in rows if r.get("kind") in ("own", "probe")]
    lines = ["| strategy | bucket | tenants | n | recall@10 [95% CI, tenant bootstrap] | under-filled | p50 ms | p95 ms | plans |",
             "|---|---|---|---|---|---|---|---|---|"]
    for s in dict.fromkeys(r["strategy"] for r in data):
        for b in BUCKETS:
            sel = [r for r in data if r["strategy"] == s and r["bucket"] == b]
            if not sel:
                continue
            m, lo, hi = cluster_ci(np.array([r["recall@10"] for r in sel]), np.array([r["tenant"] for r in sel]), n=2000)
            under = np.mean([r["returned"] < min(K, r["tenant_size"]) for r in sel])
            lat = np.array([r["latency_ms"] for r in sel])
            pl = defaultdict(int)
            for r in sel:
                pl[r["plan"]] += 1
            lines.append(f"| {s} | {b} | {len({r['tenant'] for r in sel})} | {len(sel)} | {m:.3f} [{lo:.3f}, {hi:.3f}] | "
                         f"{under:.3f} | {np.percentile(lat, 50):.2f} | {np.percentile(lat, 95):.2f} | "
                         f"{', '.join(f'{k} {v}' for k, v in sorted(pl.items()))} |")
    lines += ["", "| strategy | own-tenant queries | nDCG@10 | nDCG@10 exact (numpy) |", "|---|---|---|---|"]
    for s in dict.fromkeys(r["strategy"] for r in data):
        sel = [r for r in data if r["strategy"] == s and r["kind"] == "own"]
        if sel:
            lines.append(f"| {s} | {len(sel)} | {np.mean([r['ndcg@10'] for r in sel]):.4f} | "
                         f"{np.mean([r['ndcg@10_exact_np'] for r in sel]):.4f} |")
    return "\n".join(lines)


def parse(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datasets", default="scifact,nfcorpus,arguana,scidocs")
    ap.add_argument("--tenants", type=int, default=200)
    ap.add_argument("--zipf", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--queries", choices=["tune", "report"], required=True,
                    help="tune: dev/train queries (use with the tuning seed); report: held-out test queries")
    ap.add_argument("--max-queries-per-split", type=int, default=1000)
    ap.add_argument("--probes", type=int, default=20, help="probe queries per tenant (recall in every tenant)")
    ap.add_argument("--max-jobs", type=int, default=0, help="random subsample of queries (smoke runs only)")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--warmup", type=int, default=1)
    ap.add_argument("--strategies", default="")
    ap.add_argument("--m", type=int, default=16)
    ap.add_argument("--efc", type=int, default=64)
    ap.add_argument("--schema", default="c3")
    ap.add_argument("--reuse-table", action="store_true")
    ap.add_argument("--tau", type=int, default=0, help="build the partitioned table; HNSW on tenants with >= tau docs")
    ap.add_argument("--pg-dsn", default=config.PG_DSN)
    ap.add_argument("--embedder", choices=["ollama", "fake"], default="ollama")
    ap.add_argument("--model", default=config.EMBED_MODEL)
    ap.add_argument("--query-variant", default="plain", help="query prefix set from embed.PREFIXES (docs are always plain)")
    ap.add_argument("--tenant-mode", choices=["zipf", "dataset"], default="zipf")
    return ap.parse_args(argv)


if __name__ == "__main__":
    run(parse())
