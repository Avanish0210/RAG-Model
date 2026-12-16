"""Needs a PostgreSQL server: set BENCH_TEST_PG_DSN, e.g. postgresql://postgres@localhost:5433/rag_database
(these tests only touch schema 'bench_test' and drop it afterwards)."""
import json
import os

import pytest
from ragbench import run_baselines
from ragbench.pgfts import PgFts, or_query

DSN = os.environ.get("BENCH_TEST_PG_DSN")
pytestmark = pytest.mark.skipif(not DSN, reason="BENCH_TEST_PG_DSN not set")


@pytest.fixture()
def conn():
    import psycopg
    c = psycopg.connect(DSN, autocommit=True)
    c.execute("DROP SCHEMA IF EXISTS bench_test CASCADE")
    c.execute("CREATE SCHEMA bench_test")
    c.execute("SET search_path TO bench_test")
    yield c
    c.execute("DROP SCHEMA bench_test CASCADE")
    c.close()


# ---------- SQL copied from HybridSearchRepository.java (stand-in table without the vector column) ----------
KEYWORD_SQL = """
SELECT id::text, content, metadata::text,
       ts_rank_cd(searchable_text, to_tsquery('english', %s)) AS score
FROM vector_store
WHERE metadata ->> 'userId' = %s
  AND metadata ->> 'active' = 'true'
  AND searchable_text @@ to_tsquery('english', %s)
{doc}ORDER BY score DESC
LIMIT %s"""
REFRESH_SQL = """
UPDATE vector_store
SET searchable_text = to_tsvector('english', lower(regexp_replace(coalesce(content, ''), '\\s+', ' ', 'g')))
WHERE metadata ->> 'documentId' = %s AND metadata ->> 'userId' = %s
  AND coalesce(metadata ->> 'version', '') = %s"""
DEACTIVATE_SQL = """
UPDATE vector_store
SET metadata = (metadata::jsonb || jsonb_build_object('active', false))::{col}
WHERE metadata ->> 'documentId' = %s AND metadata ->> 'userId' = %s
  AND coalesce(metadata ->> 'version', '') <> %s
  AND coalesce(metadata ->> 'active', 'true') <> 'false'"""
COLUMN_TYPE_SQL = """SELECT data_type FROM information_schema.columns
WHERE table_schema = current_schema() AND table_name = 'vector_store' AND column_name = 'metadata'"""


def _make_store(c, col="json"):
    c.execute(f"CREATE TABLE vector_store (id uuid DEFAULT gen_random_uuid() PRIMARY KEY, content text, "
              f"metadata {col}, searchable_text tsvector)")
    rows = [
        ("u1", "d1", 1, "spring dependency injection scope of a bean"),
        ("u1", "d1", 2, "spring bean scopes singleton prototype"),
        ("u1", "d2", 1, "quantum chromodynamics lattice gauge"),
        ("u2", "d9", 1, "spring dependency injection secret tenant two document"),
    ]
    for user, doc, ver, text in rows:
        meta = {"userId": user, "documentId": doc, "version": ver, "active": True, "ingestedAtEpochMs": 1}
        c.execute("INSERT INTO vector_store (content, metadata) VALUES (%s, %s)", (text, json.dumps(meta)))
    for user, doc, ver in {("u1", "d1", "1"), ("u1", "d1", "2"), ("u1", "d2", "1"), ("u2", "d9", "1")}:
        c.execute(REFRESH_SQL, (doc, user, ver))


def _search(c, user, q, doc=None):
    sql = KEYWORD_SQL.format(doc="  AND metadata ->> 'documentId' = %s\n" if doc else "")
    args = [or_query(q), user, or_query(q)] + ([doc] if doc else []) + [10]
    return [r[1] for r in c.execute(sql, args).fetchall()]


def test_keyword_or_semantics_and_tenant_isolation(conn):
    _make_store(conn)
    hits = _search(conn, "u1", "what is the dependency injection scope of a bean")
    assert any("dependency injection" in h for h in hits)
    assert not any("tenant two" in h for h in hits)               # other tenant never appears
    # the old behaviour (plainto_tsquery = AND of every word) finds nothing for this natural question
    old = conn.execute("""SELECT count(*) FROM vector_store WHERE metadata ->> 'userId'='u1'
                          AND searchable_text @@ plainto_tsquery('english', %s)""",
                       ("what is the dependency injection scope of a bean",)).fetchone()[0]
    assert old == 0 or old < len(hits)
    assert _search(conn, "u1", "quantum lattice", doc="d2") and not _search(conn, "u1", "quantum lattice", doc="d1")


@pytest.mark.parametrize("col", ["json", "jsonb"])
def test_deactivate_old_versions_keeps_rows_and_metadata(conn, col):
    _make_store(conn, col)
    assert conn.execute(COLUMN_TYPE_SQL).fetchone()[0] == col
    n = conn.execute(DEACTIVATE_SQL.format(col=col), ("d1", "u1", "2")).rowcount
    assert n == 1                                                  # only the version-1 chunk
    assert conn.execute("select count(*) from vector_store").fetchone()[0] == 4   # nothing deleted
    row = conn.execute("""select metadata::text from vector_store where metadata->>'version'='1'
                          and metadata->>'documentId'='d1'""").fetchone()[0]
    meta = json.loads(row)
    assert meta["active"] is False and meta["userId"] == "u1" and meta["ingestedAtEpochMs"] == 1
    hits = _search(conn, "u1", "spring bean scope")
    assert hits == ["spring bean scopes singleton prototype"]       # the stale v1 chunk no longer retrievable
    assert conn.execute(DEACTIVATE_SQL.format(col=col), ("d1", "u1", "2")).rowcount == 0   # idempotent


def test_pgfts_class_and_pipeline(conn, tmp_path, monkeypatch):
    f = PgFts(DSN, "bench_test", "fts_t")
    f.build(["a", "b", "c"], ["the cat sat on the mat", "quantum chromodynamics lattice gauge", "dogs run in parks"])
    assert f.search("lattice gauge theory of quarks", 5, "or")[0][0] == "b"
    assert f.search("lattice gauge theory of quarks", 5, "and") == []   # AND needs every word
    assert f.search("the", 5, "or") == []
    f.close()


def test_pipeline_with_pg(tmp_path, monkeypatch):
    from conftest import make_synth
    home = tmp_path / "home"
    (home / "datasets").mkdir(parents=True)
    make_synth(home / "datasets")
    monkeypatch.setenv("RAG_EVAL_HOME", str(home))
    monkeypatch.setattr("ragbench.config.PG_SCHEMA", "bench_test")
    out = run_baselines.run(run_baselines.parse(
        ["--dataset", "synth", "--embedder", "fake", "--variants", "plain", "--with-pg", "--pg-dsn", DSN]))
    summary = (out / "summary.csv").read_text(encoding="utf-8")
    for name in ["pg_or", "pg_and", "pg_rank", "rrf_pgor_plain", "rrf_pgrank_plain"]:
        assert name in summary
    import psycopg
    with psycopg.connect(DSN, autocommit=True) as c:
        c.execute("DROP SCHEMA IF EXISTS bench_test CASCADE")
