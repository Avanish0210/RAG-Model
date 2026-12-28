import json
import os

import numpy as np
import pytest

from ragbench import c3


def unit(n, d, seed=0):
    m = np.random.default_rng(seed).normal(size=(n, d)).astype(np.float32)
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def test_exact_topk_matches_brute_force():
    m, q = unit(500, 16), unit(1, 16, 1)[0]
    members = np.arange(0, 500, 3)
    rows, dist = c3.exact_topk(m, members, q)
    brute = sorted(members, key=lambda i: 1 - m[i] @ q)[:10]
    assert list(rows) == brute
    assert np.all(np.diff(dist) >= 0)
    rows, _ = c3.exact_topk(m, np.array([4, 7]), q)          # tenant smaller than k
    assert sorted(rows) == [4, 7]


def test_recall_vs_exact_known_answers():
    ex = np.array([0.1, 0.2, 0.3, 0.4])
    assert c3.recall_vs_exact([0.1, 0.2, 0.3, 0.4], ex) == 1.0
    assert c3.recall_vs_exact([0.1, 0.2, 0.5, 0.6], ex) == 0.5
    assert c3.recall_vs_exact([], ex) == 0.0
    assert c3.recall_vs_exact([0.1, 0.4, 0.4, 0.4], ex) == 1.0     # ties at the k-th distance count
    assert c3.recall_vs_exact([], np.array([])) == 1.0


def test_sql_forms_block_the_intended_index():
    assert "+ 0" in c3.sql_for("exact", "c3") and "tenant = " in c3.sql_for("exact", "c3")
    assert "tenant + 0" in c3.sql_for("index", "c3")


DSN = os.environ.get("BENCH_TEST_PG_DSN")


@pytest.mark.skipif(not DSN, reason="BENCH_TEST_PG_DSN not set")
def test_pg_strategies_against_numpy():
    psycopg = pytest.importorskip("psycopg")
    m = unit(3000, 32, 2)
    ids = [f"d{i}" for i in range(3000)]
    doc_t = {d: (0 if i < 2000 else 1 if i < 2900 else 2) for i, d in enumerate(ids)}
    conn = psycopg.connect(DSN, autocommit=True, prepare_threshold=None)
    try:
        c3.build_table(conn, "c3_test", ids, m, doc_t, 16, 64, log=lambda *_: None)
        members = {t: np.array([i for i, d in enumerate(ids) if doc_t[d] == t]) for t in (0, 1, 2)}
        for name in ("exact", "hnsw_strict_ef40", "hnsw_off_ef40", "planner_default"):
            settings, form = c3.STRATEGIES[name]
            c3.apply_settings(conn, {**settings, **(c3.FORCE_INDEX if form == "index" else {})})
            sql = c3.sql_for(form, "c3_test")
            for t in (0, 1, 2):
                q = unit(1, 32, 10 + t)[0]
                res = conn.execute(sql, {"q": c3.vec_literal(q), "t": t}).fetchall()
                _, ex_d = c3.exact_topk(m, members[t], q)
                rec = c3.recall_vs_exact([float(r[1]) for r in res], ex_d)
                ms, plan = c3.server_time(conn, sql, {"q": c3.vec_literal(q), "t": t})
                assert ms > 0
                if name == "exact":
                    assert rec == 1.0 and plan in ("btree", "seq")
                if form == "index":
                    assert plan == "hnsw"
                assert all(int(r[0][1:]) in set(members[t]) for r in res)   # never leaks another tenant
        info = c3.build_partitions(conn, "c3_test", doc_t, 500, 16, 64, log=lambda *_: None)
        assert info["partition_hnsw_count"] == 2                   # tenants of 2000 and 900 rows, not the 100-row one
        settings, form = c3.STRATEGIES["partition_forced"]
        c3.apply_settings(conn, settings)
        sql = c3.sql_for(form, "c3_test")
        plans = {t: c3.server_time(conn, sql, {"q": c3.vec_literal(unit(1, 32, 5)[0]), "t": t})[1] for t in (0, 2)}
        assert plans == {0: "hnsw", 2: "seq"}
        res = conn.execute(sql, {"q": c3.vec_literal(unit(1, 32, 5)[0]), "t": 2}).fetchall()
        _, ex_d = c3.exact_topk(m, members[2], unit(1, 32, 5)[0])
        assert c3.recall_vs_exact([float(r[1]) for r in res], ex_d) == 1.0
        # partial HNSW indexes on one table: big tenants use their own partial index, small ones the B-tree
        info = c3.build_partial(conn, "c3_test", doc_t, 500, 16, 64, log=lambda *_: None)
        assert info["partial_hnsw_count"] == 2
        q0 = c3.vec_literal(unit(1, 32, 5)[0])
        for strat in ("partial_forced", "partial_default"):
            settings, form = c3.STRATEGIES[strat]
            c3.apply_settings(conn, settings)
            sql = c3.sql_for(form, "c3_test")
            plan0 = c3.server_time(conn, sql, {"q": q0, "t": 0})[1]
            plan_small = c3.server_time(conn, sql, {"q": q0, "t": 2})[1]
            assert plan_small != "hnsw"                              # no partial index for the 100-row tenant
            if strat == "partial_forced":
                assert plan0 == "hnsw"
            js = json.dumps(conn.execute("EXPLAIN (FORMAT JSON) " + sql, {"q": q0, "t": 0}).fetchone()[0])
            assert "docs_pi_t1_hnsw" not in js and "docs_pi_t2_hnsw" not in js    # never another tenant's index
            for t in (0, 2):
                res = conn.execute(sql, {"q": q0, "t": t}).fetchall()
                assert all(int(r[0][1:]) in set(members[t]) for r in res)
        # half-precision exact scan: needs the emb_h column; near-perfect recall, true distances returned
        conn.execute("RESET ALL")
        conn.execute("ALTER TABLE c3_test.docs ADD COLUMN emb_h halfvec(32)")
        conn.execute("UPDATE c3_test.docs SET emb_h = emb::halfvec(32)")
        sql = c3.sql_for("exact_half", "c3_test")
        for t in (0, 1, 2):
            res = conn.execute(sql, {"q": q0, "t": t}).fetchall()
            _, ex_d = c3.exact_topk(m, members[t], unit(1, 32, 5)[0])
            assert c3.recall_vs_exact([float(r[1]) for r in res], ex_d) >= 0.9
            assert all(int(r[0][1:]) in set(members[t]) for r in res)
    finally:
        conn.execute("RESET ALL")
        conn.execute("DROP SCHEMA IF EXISTS c3_test CASCADE")


def test_query_roles_never_overlap():
    assert c3.query_role("fiqa", "dev", "1", True) == "tune"
    assert c3.query_role("fiqa", "test", "1", True) == "report"
    roles = [c3.query_role("trec-covid", "test", str(i), False) for i in range(2000)]
    share = roles.count("tune") / len(roles)
    assert 0.25 < share < 0.35                                     # fixed 30% held out for tuning
    assert roles == [c3.query_role("trec-covid", "test", str(i), False) for i in range(2000)]   # deterministic
