"""PostgreSQL full-text retriever that mirrors the Spring app's keyword search.

Same text normalisation, same 'english' configuration, same ts_rank_cd ranking, same OR query as the
app's HybridSearchRepository + TsQueryBuilder. ts_rank_cd does NOT use corpus-level IDF, so this is
not BM25: that is exactly why BM25 is a separate baseline.
"""
from __future__ import annotations

import re

_SPLIT = re.compile(r"[\W_]+", re.UNICODE)
MAX_TERMS = 32


def or_query(text: str | None) -> str:
    """Python twin of TsQueryBuilder.orQuery (Java). Keep the two in sync."""
    if not text or not text.strip():
        return ""
    terms: list[str] = []
    for tok in _SPLIT.split(text.lower()):
        if tok and tok not in terms:
            terms.append(tok)
            if len(terms) == MAX_TERMS:
                break
    return " | ".join(terms)


class PgFts:
    def __init__(self, dsn: str, schema: str, table: str):
        import psycopg
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", schema) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", table):
            raise ValueError("schema and table must be simple identifiers")
        self.conn = psycopg.connect(dsn, autocommit=True)
        self.schema, self.table = schema, table
        self.fq = f"{schema}.{table}"

    def build(self, doc_ids: list[str], texts: list[str]) -> None:
        c = self.conn
        c.execute(f"CREATE SCHEMA IF NOT EXISTS {self.schema}")
        c.execute(f"DROP TABLE IF EXISTS {self.fq}")
        c.execute(f"CREATE TABLE {self.fq} (doc_id text PRIMARY KEY, content text NOT NULL, tsv tsvector)")
        with c.cursor() as cur, cur.copy(f"COPY {self.fq} (doc_id, content) FROM STDIN") as cp:
            for d, t in zip(doc_ids, texts):
                cp.write_row((d, t))
        c.execute(f"""UPDATE {self.fq}
                      SET tsv = to_tsvector('english', lower(regexp_replace(coalesce(content, ''), '\\s+', ' ', 'g')))""")
        c.execute(f"CREATE INDEX {self.table}_tsv_idx ON {self.fq} USING gin (tsv)")
        c.execute(f"ANALYZE {self.fq}")

    def search(self, query: str, k: int, mode: str = "or", rank: str = "cd", norm: int = 0) -> list[tuple[str, float]]:
        """rank: 'cd' = ts_rank_cd (the app), 'rank' = ts_rank.
        norm: Postgres normalisation bit mask (1 = 1+log(length), 2 = /length, 32 = r/(r+1), ...)."""
        if rank not in ("cd", "rank") or not isinstance(norm, int) or not 0 <= norm <= 63:
            raise ValueError("rank must be 'cd' or 'rank'; norm an int in 0..63")
        rank_fn = "ts_rank_cd" if rank == "cd" else "ts_rank"
        if mode == "or":
            q = or_query(query)
            if not q:
                return []
            fn, arg = "to_tsquery", q
        elif mode == "and":   # the app's old behaviour (plainto_tsquery): kept to quantify that bug
            fn, arg = "plainto_tsquery", query
        else:
            raise ValueError("mode must be 'or' or 'and'")
        sql = (f"SELECT doc_id, {rank_fn}(tsv, {fn}('english', %s), {norm}) AS s FROM {self.fq} "
               f"WHERE tsv @@ {fn}('english', %s) ORDER BY s DESC, doc_id LIMIT %s")
        with self.conn.cursor() as cur:
            cur.execute(sql, (arg, arg, k))
            return [(r[0], float(r[1])) for r in cur.fetchall()]

    def close(self) -> None:
        self.conn.close()
