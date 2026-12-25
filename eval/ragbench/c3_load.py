"""E28: concurrent read load and write load on the C3 layouts, measured with pgbench inside the container.

Runs on whatever tables a finished C3 run left in --schema (docs with shared HNSW and emb_h, docs_p, docs_pi).
Query vectors of that run's held-out own-tenant queries go into <schema>.cq, so pgbench never crosses the
Windows-to-WSL port relay (E3, D10). Each read transaction looks up one query vector by number (\\gset) and
runs the strategy's SQL with the vector substituted as a literal, so the planner sees the same text as in C3.

    python -m ragbench.c3_load --run <c3 result stamp> [--clients 1,4,8,16] [--write-rates 0,50] [--duration 60]
    python -m ragbench.c3_load --run <stamp> --smoke        # 5 s cells, 2 strategies, to check the plumbing
"""
from __future__ import annotations

import argparse
import io
import json
import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import config
from .c3 import K, STRATEGIES, FORCE_INDEX, load_pooled, vec_literal

CONTAINER = "AIClinic"
DB = "rag_database"
RESULTS = Path(__file__).resolve().parents[1] / "RAG-Research" / "results"
BUCKETS = ["<0.1%", "0.1-1%", "1-10%", ">=10%"]
DEFAULT_STRATS = "exact,x_exact_halfvec,planner_default,hnsw_strict_ef40,partition_default,partial_default"


def dexec(args: list[str], env: dict | None = None, stdin: str | None = None, check=True) -> str:
    cmd = ["docker", "exec", "-i"]
    for k, v in (env or {}).items():
        cmd += ["-e", f"{k}={v}"]
    cmd += [CONTAINER] + args
    p = subprocess.run(cmd, input=stdin, capture_output=True, text=True, encoding="utf-8")
    if check and p.returncode != 0:
        raise RuntimeError(f"{' '.join(args[:3])}: {p.stderr[-2000:]}")
    return p.stdout


def psql(sql: str, check=True) -> str:
    return dexec(["psql", "-U", "postgres", "-d", DB, "-v", "ON_ERROR_STOP=1", "-qAt"], stdin=sql, check=check)


def read_sql(form: str, schema: str) -> str:
    """The C3 SQL (c3.sql_for) with the query vector as a pgbench variable inside a literal."""
    q = "':qv'::vector"
    if form == "partial":
        return f"SELECT id, emb <=> {q} FROM {schema}.docs_pi WHERE tenant = :t ORDER BY emb <=> {q} LIMIT {K};"
    if form == "exact_half":
        return (f"SELECT id, emb <=> {q} FROM (SELECT id, emb FROM {schema}.docs WHERE tenant = :t "
                f"ORDER BY (emb_h <=> ':qv'::halfvec) + 0 LIMIT {K}) s;")
    if form == "partition":
        return f"SELECT id, emb <=> {q} FROM {schema}.docs_p WHERE tenant = :t ORDER BY emb <=> {q} LIMIT {K};"
    if form == "exact":
        return f"SELECT id, emb <=> {q} FROM {schema}.docs WHERE tenant = :t ORDER BY (emb <=> {q}) + 0 LIMIT {K};"
    if form == "index":
        return f"SELECT id, emb <=> {q} FROM {schema}.docs WHERE tenant + 0 = :t ORDER BY emb <=> {q} LIMIT {K};"
    return f"SELECT id, emb <=> {q} FROM {schema}.docs WHERE tenant = :t ORDER BY emb <=> {q} LIMIT {K};"


WRITE_SAMPLE = 20000


def write_sql(form: str, schema: str, n: int, source: str = "docs") -> str:
    """source 'docs' (E32 on): copy a random sampled corpus row (its vector and tenant) from cw.
    source 'queries' (E28, E31): copy a held-out query vector into the query's tenant. This makes the
    inserted rows exact neighbours of later reads, so it biases read latency; kept only to reproduce E28/E31."""
    table = {"partition": "docs_p", "partial": "docs_pi"}.get(form, "docs")
    if source == "queries":
        cols, sel, src, hi = "id, tenant, emb", "'w_' || md5(random()::text), tenant, qv::vector", "cq", n
        if table == "docs":
            cols += ", emb_h"; sel += ", qv::halfvec"
    else:
        cols, sel, src, hi = "id, tenant, emb", "'w_' || md5(random()::text), tenant, emb", "cw", WRITE_SAMPLE
        if table == "docs":
            cols += ", emb_h"; sel += ", emb::halfvec"
    return f"\\set i random(1, {hi})\nINSERT INTO {schema}.{table} ({cols}) SELECT {sel} FROM {schema}.{src} WHERE i = :i;\n"


def load_queries(schema: str, run_dir: Path, per_bucket: int, seed: int) -> dict[str, tuple[int, int]]:
    man = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    a = man["args"]
    pq = pd.read_csv(run_dir / "per_query.csv")
    own = pq[pq.kind == "own"][["qid", "tenant", "bucket"]].drop_duplicates("qid")
    rng = np.random.default_rng(seed)
    pick = []
    for b in BUCKETS:
        x = own[own.bucket == b]
        if len(x):
            pick.append(x.iloc[rng.permutation(len(x))[:per_bucket]].sort_values("qid"))
    sel = pd.concat(pick)
    names = [n.strip() for n in a["datasets"].split(",")]
    _, _, qids, qmat, _, _ = load_pooled(names, a.get("embedder", "ollama"), a["model"],
                                         a.get("max_queries_per_split", 1000), a.get("query_variant", "plain"))
    qidx = {q: i for i, q in enumerate(qids)}
    buf = io.StringIO()
    ranges, i = {}, 0
    for b in BUCKETS:
        x = sel[sel.bucket == b]
        if not len(x):
            continue
        lo = i + 1
        for _, r in x.iterrows():
            i += 1
            buf.write(f"{i}\t{int(r.tenant)}\t{b}\t{vec_literal(qmat[qidx[r.qid]])}\n")
        ranges[b] = (lo, i)
    psql(f"DROP TABLE IF EXISTS {schema}.cq; CREATE TABLE {schema}.cq (i int PRIMARY KEY, tenant int, bucket text, qv text);")
    psql(f"\\copy {schema}.cq FROM STDIN\n" + buf.getvalue() + "\\.\n")
    return ranges


def pgoptions(settings: dict) -> str:
    return " ".join(f"-c {k}={v}" for k, v in settings.items())


def run_cell(tag: str, strat: str, schema: str, ranges: dict, clients: int, rate: int, n: int,
             duration: int, warmup: int, source: str = "docs") -> pd.DataFrame:
    settings, form = STRATEGIES[strat]
    env = {"PGOPTIONS": pgoptions({**settings, **(FORCE_INDEX if form == "index" else {})})}
    d = f"/tmp/c3load/{tag}"
    files = []
    for b, (lo, hi) in ranges.items():
        s = (f"\\set i random({lo}, {hi})\nSELECT tenant AS t, qv FROM {schema}.cq WHERE i = :i \\gset\n"
             + read_sql(form, schema) + "\n")
        files.append((b, f"{d}/r{len(files)}.sql", s))
    dexec(["sh", "-c", f"rm -rf {d} && mkdir -p {d}"])
    for _, path, s in files:
        dexec(["sh", "-c", f"cat > {path}"], stdin=s)
    dexec(["sh", "-c", f"cat > {d}/w.sql"], stdin=write_sql(form, schema, n, source))
    fargs = sum((["-f", f"{p}@1"] for _, p, _ in files), [])
    base = ["pgbench", "-n", "-U", "postgres", "-d", DB, "-c", str(clients), "-j", str(min(clients, 8))]
    if warmup:
        dexec(base + ["-T", str(warmup)] + fargs, env=env)
    writer = None
    if rate:
        wcmd = ["docker", "exec", CONTAINER, "pgbench", "-n", "-U", "postgres", "-d", DB, "-c", "2", "-j", "2",
                "-R", str(rate), "-T", str(duration + 2), "-f", f"{d}/w.sql", "--log", f"--log-prefix={d}/w"]
        writer = subprocess.Popen(wcmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(1)
    out = dexec(base + ["-T", str(duration), "--log", f"--log-prefix={d}/r"] + fargs, env=env)
    wout = writer.communicate()[0] if writer else ""
    logs = dexec(["sh", "-c", f"cat {d}/r.*"])
    df = pd.read_csv(io.StringIO(logs), sep=" ", header=None,
                     names=["client", "tx", "us", "script", "epoch", "epoch_us"])
    df["bucket"] = df.script.map({i: b for i, (b, _, _) in enumerate(files)})
    df["strategy"], df["clients"], df["write_rate"] = strat, clients, rate
    wdone = 0
    if rate:
        wl = dexec(["sh", "-c", f"cat {d}/w.* 2>/dev/null || true"])
        wdone = sum(1 for _ in wl.splitlines())
    df["writes_done"] = wdone
    dexec(["sh", "-c", f"rm -rf {d}"])
    if rate:
        table = {"partition": "docs_p", "partial": "docs_pi"}.get(form, "docs")
        psql(f"DELETE FROM {schema}.{table} WHERE id LIKE 'w\\_%';")
        psql(f"VACUUM (ANALYZE) {schema}.{table};")
    tps = [l for l in out.splitlines() if l.startswith("tps")]
    print(f"{tag}: {len(df)} tx, {tps[0] if tps else ''}, writes {wdone}", flush=True)
    return df


def summarize(df: pd.DataFrame, duration: int) -> str:
    g = df.groupby(["strategy", "write_rate", "clients", "bucket"])
    t = g.us.agg(n="size", p50=lambda v: np.percentile(v, 50) / 1000, p95=lambda v: np.percentile(v, 95) / 1000)
    t["qps"] = t.n / duration
    tot = df.groupby(["strategy", "write_rate", "clients"]).size() / duration / (df["rep"].nunique() if "rep" in df else 1)
    lines = ["# E28 concurrent load", "", "Latency per read transaction (vector lookup + query), ms; qps = completed reads per second.", "",
             "| strategy | writes/s | clients | total qps | " + " | ".join(f"{b} p50 / p95" for b in BUCKETS) + " |",
             "|---|---|---|---|" + "---|" * len(BUCKETS)]
    for (s, w, c), q in tot.items():
        cells = []
        for b in BUCKETS:
            if (s, w, c, b) in t.index:
                r = t.loc[(s, w, c, b)]
                cells.append(f"{r.p50:.1f} / {r.p95:.1f}")
            else:
                cells.append("—")
        lines.append(f"| {s} | {w} | {c} | {q:.0f} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="C3 result stamp whose tables are still in --schema")
    ap.add_argument("--schema", default="c3")
    ap.add_argument("--strategies", default=DEFAULT_STRATS)
    ap.add_argument("--clients", default="1,4,8,16")
    ap.add_argument("--write-rates", default="0,50")
    ap.add_argument("--duration", type=int, default=60)
    ap.add_argument("--warmup", type=int, default=10)
    ap.add_argument("--per-bucket", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--reps", type=int, default=1, help="repeat every cell; tags get _r<k> when > 1")
    ap.add_argument("--shuffle", action="store_true", help="run cells in a seeded random order (E31)")
    ap.add_argument("--write-source", choices=["docs", "queries"], default="docs",
                    help="docs: copy sampled corpus rows (E32 on); queries: copy query vectors (E28/E31, biased)")
    a = ap.parse_args(argv)
    if a.smoke:
        a.strategies, a.clients, a.write_rates, a.duration, a.warmup, a.per_bucket = \
            "exact,partition_default", "1,4", "0,20", 5, 2, 20
    run_dir = RESULTS / "c3" / a.run
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = RESULTS / "c3_load" / (stamp + ("-smoke" if a.smoke else ""))
    out.mkdir(parents=True, exist_ok=True)
    ranges = load_queries(a.schema, run_dir, a.per_bucket, a.seed)
    n = max(hi for _, hi in ranges.values())
    if a.write_source == "docs":
        psql(f"DROP TABLE IF EXISTS {a.schema}.cw; CREATE TABLE {a.schema}.cw AS SELECT row_number() OVER () AS i, tenant, emb "
             f"FROM (SELECT tenant, emb FROM {a.schema}.docs WHERE id NOT LIKE 'w\\_%' ORDER BY md5(id || '{a.seed}') LIMIT {WRITE_SAMPLE}) s; "
             f"ALTER TABLE {a.schema}.cw ADD PRIMARY KEY (i);")
    meta = {"args": vars(a), "ranges": ranges, "pgbench": dexec(["pgbench", "--version"]).strip(),
            "server_settings": psql("SELECT name || '=' || setting FROM pg_settings WHERE name IN "
                                    "('shared_buffers','work_mem','max_connections','max_parallel_workers_per_gather','jit');").split(),
            "rows": psql(f"SELECT count(*) FROM {a.schema}.docs;").strip(), "started": stamp}
    (out / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    frames = []
    cells = [(strat, rate, c, r) for r in range(a.reps)
             for strat in [s.strip() for s in a.strategies.split(",")]
             for rate in [int(x) for x in a.write_rates.split(",")]
             for c in [int(x) for x in a.clients.split(",")]]
    if a.shuffle:
        import random
        random.Random(a.seed).shuffle(cells)
    meta["order"] = [f"{s}_w{w}_c{c}_r{r}" for s, w, c, r in cells]
    (out / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    for i, (strat, rate, c, r) in enumerate(cells):
        tag = f"{strat}_w{rate}_c{c}" + (f"_r{r}" if a.reps > 1 else "")
        df = run_cell(tag, strat, a.schema, ranges, c, rate, n, a.duration, a.warmup, a.write_source)
        df["rep"] = r; df["order"] = i
        df.to_csv(out / f"{tag}.csv.gz", index=False)
        frames.append(df)
    md = summarize(pd.concat(frames), a.duration)
    (out / "summary.md").write_text(md, encoding="utf-8")
    print(md)
    print(f"\nSaved to {out}")


if __name__ == "__main__":
    main()
