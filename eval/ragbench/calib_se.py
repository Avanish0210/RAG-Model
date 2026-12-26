"""E45: the E40 calibration experiment on tenants with real owners (one Stack Exchange site = one tenant).

    python -m ragbench.calib_se fetch                          # download at a pinned revision, sizes and SHA-256 checked
    python -m ragbench.calib_se prep                           # fixed 10% sample per site + 500 held-out titles per site
    python -m ragbench.calib_se embed --model M --query-variant V
    python -m ragbench.calib_se run --model M --query-variant V --seed 1 --timing

`run` uses build/recall/timing of ragbench.calib unchanged and writes the same files, so ragbench.calib_policy reads both.
"""
import argparse
import csv
import datetime
import gzip
import hashlib
import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import psycopg
import requests

from . import calib, config
from .embed import SbertEmbedder, _slug, embed_corpus_cached
from .embed_beir import ParallelEmbedder

REPO, REV = "flax-sentence-embeddings/stackexchange_title_body_jsonl", "a3d99bf21570ed043e19e41af46f3f19bf4e4bb6"
SKIP = {"stackoverflow.com-Posts.jsonl.gz", "math.stackexchange.com.jsonl.gz", "small_stackexchanges.jsonl.gz"}
RATE, SAMPLE_SEED, N_CAL, N_EVAL, TAU = 0.10, 7, 200, 300, 1000
EXTRA = None                                                 # optional hook that adds query sources
NAME, OUT = "stackexchange", "calib_se"                      # ragbench.calib_ms sets these for the MS MARCO hosts
ROOT = config.subdir("datasets", NAME)


def files():
    d = requests.get(f"https://huggingface.co/api/datasets/{REPO}/revision/{REV}?blobs=true", timeout=60).json()
    assert d["sha"] == REV
    return [(s["rfilename"], s["size"], s["lfs"]["sha256"]) for s in d["siblings"]
            if s["rfilename"].endswith(".jsonl.gz") and s["rfilename"] not in SKIP]


def fetch(a):
    (ROOT / "raw").mkdir(exist_ok=True)
    fs = files()
    print(f"{len(fs)} files, {sum(x[1] for x in fs) / 1e9:.2f} GB", flush=True)

    def one(f):
        name, size, sha = f
        p = ROOT / "raw" / name
        for attempt in range(6):
            if p.exists() and p.stat().st_size == size:
                break
            try:
                with requests.get(f"https://huggingface.co/datasets/{REPO}/resolve/{REV}/{name}", stream=True, timeout=120) as r:
                    r.raise_for_status()
                    with open(p, "wb") as o:
                        for b in r.iter_content(1 << 20):
                            o.write(b)
            except requests.RequestException as e:
                print(f"{name}: {type(e).__name__}, attempt {attempt + 1}", flush=True)
                time.sleep(2 ** attempt)
        assert hashlib.sha256(p.read_bytes()).hexdigest() == sha, name
        return name
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, fs))
    (ROOT / "source.json").write_text(json.dumps({"repo": REPO, "revision": REV, "files": fs}, indent=1))
    print("all files verified")


def prep(a):
    counts = {}
    with open(ROOT / "docs.jsonl", "w", encoding="utf-8") as fd, open(ROOT / "queries.jsonl", "w", encoding="utf-8") as fq:
        for p in sorted((ROOT / "raw").glob("*.jsonl.gz")):
            site = p.name[:-len(".jsonl.gz")]
            with gzip.open(p, "rt", encoding="utf-8") as f:
                rows = f.readlines()
            rng = np.random.default_rng([SAMPLE_SEED, int(hashlib.sha1(site.encode()).hexdigest()[:8], 16)])
            perm, n = rng.permutation(len(rows)), round(RATE * len(rows))
            counts[site] = {"questions": len(rows), "docs": n}
            if n < TAU:
                continue
            for i in sorted(perm[:n]):
                fd.write(json.dumps({"id": f"{site}/{i}", "text": json.loads(rows[i])["texts"][1]}) + "\n")
            for i in perm[n:n + N_CAL + N_EVAL]:
                fq.write(json.dumps({"id": f"{site}/{i}", "text": json.loads(rows[i])["texts"][0]}) + "\n")
    (ROOT / "sample.json").write_text(json.dumps({"rate": RATE, "seed": SAMPLE_SEED, "sites": counts}, indent=1))
    kept = [c["docs"] for c in counts.values() if c["docs"] >= TAU]
    print(f"{len(counts)} sites, {len(kept)} kept, {sum(kept)} docs, sizes {min(kept)}..{max(kept)}")


def load(a):
    def read(name):
        with open(ROOT / name, encoding="utf-8") as f:
            r = [json.loads(x) for x in f]
        return [x["id"] for x in r], [x["text"] for x in r]
    ids, texts = read("docs.jsonl")
    qids, qtexts = read("queries.jsonl")
    cache = config.subdir("cache", "emb", NAME, _slug(a.model))
    doc = ParallelEmbedder(a.model, config.OLLAMA_URL, "plain", batch_size=64)
    qry = ParallelEmbedder(a.model, config.OLLAMA_URL, a.query_variant, batch_size=64)
    if a.model.startswith("sentence-transformers/"):
        doc, qry = SbertEmbedder(a.model), SbertEmbedder(a.model, a.query_variant)
    qpath = cache / f"queries_{a.query_variant}_{hashlib.sha1(chr(10).join(qids).encode()).hexdigest()[:12]}.npy"
    if not qpath.exists():
        np.save(qpath, qry.embed(qtexts, "query"))
    mat = embed_corpus_cached(doc, ids, texts, cache / "docs", log=lambda m: print(m, flush=True))
    return ids, mat.astype(np.float32), qids, np.load(qpath).astype(np.float32)


def run(a):
    t0 = time.time()
    ids, mat, qids, qmat = load(a)
    site = np.array([x.rsplit("/", 1)[0] for x in ids])
    qsite = np.array([x.rsplit("/", 1)[0] for x in qids])
    names = sorted(set(site))                                   # tenant number = position in this list
    rng = np.random.default_rng(4500 + a.seed)
    cal, ev = {}, {}
    for s in names:
        q = rng.permutation(np.flatnonzero(qsite == s))
        nc = min(N_CAL, len(q) // 2)                            # 200 whenever a site has all 500 titles
        cal[s], ev[s] = q[:nc], q[nc:nc + N_EVAL]
    pick = sorted(range(len(names)), key=lambda t: -(site == names[t]).sum())
    if a.max_tenants:
        pick = [pick[i] for i in np.linspace(0, len(pick) - 1, a.max_tenants).astype(int)]
    print(f"loaded {time.time() - t0:.0f}s: {len(ids)} docs, {len(names)} sites", flush=True)
    X, srcs = {}, {}
    for t in pick:
        s = names[t]
        rows = np.flatnonzero(site == s)
        X[t] = mat[rows]
        b = rng.choice(np.concatenate([cal[o] for o in names if o != s]), N_CAL, replace=False)
        v = rng.choice(len(rows), N_CAL, replace=False)
        srcs[t] = {"own_cal": (qmat[cal[s]], None, [qids[i] for i in cal[s]]), "own_eval": (qmat[ev[s]], None, [qids[i] for i in ev[s]]),
                   "borrowed": (qmat[b], None, [qids[i] for i in b]), "stored": (X[t][v], v, [ids[rows[i]] for i in v])}
    if EXTRA:
        EXTRA(a, names, pick, srcs)
    with psycopg.connect(config.PG_DSN, autocommit=True) as c:
        c.execute(f"DROP SCHEMA IF EXISTS {calib.S} CASCADE")
        c.execute(f"CREATE SCHEMA {calib.S}")
    out = config.subdir("results", "calib_smoke" if a.max_tenants else OUT, datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    with ThreadPoolExecutor(4) as ex:
        built = dict(zip(pick, ex.map(lambda t: calib.build(config.PG_DSN, t, X[t], srcs[t], TAU), pick)))
    print(f"built {time.time() - t0:.0f}s", flush=True)
    with ThreadPoolExecutor(6) as ex:
        rec = dict(zip(pick, ex.map(lambda t: calib.recall(config.PG_DSN, t, srcs[t]), pick)))
    print(f"recall {time.time() - t0:.0f}s", flush=True)
    with open(out / "recall.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["tenant", "tenant_size", "source", "qid", "ef", "recall@10"])
        for t in pick:
            for (s, j, ef), v in sorted(rec[t].items()):
                w.writerow([t, len(X[t]), s, srcs[t][s][2][j], ef, v])
    if a.timing:
        with open(out / "latency.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["tenant", "tenant_size", "ef", "j", "ms"])
            for t in pick:
                for ef, v in calib.timing(config.PG_DSN, t, a.timing_queries, True, rng).items():
                    w.writerows([t, len(X[t]), ef, j, x] for j, x in enumerate(v))
        print(f"timing {time.time() - t0:.0f}s", flush=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    (out / "manifest.json").write_text(json.dumps({"args": vars(a), "commit": commit, "n_docs": len(ids), "sites": names, "build_s": built,
                                                   "efs": calib.EFS, "rate": RATE, "sample_seed": SAMPLE_SEED, "revision": REV, "data": NAME}, indent=2))
    with psycopg.connect(config.PG_DSN, autocommit=True) as c:
        c.execute(f"DROP SCHEMA {calib.S} CASCADE")
    print(f"done {time.time() - t0:.0f}s -> {out}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["fetch", "prep", "embed", "run"])
    ap.add_argument("--model", default=config.EMBED_MODEL)
    ap.add_argument("--query-variant", default="plain")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--timing", action="store_true")
    ap.add_argument("--timing-queries", type=int, default=30)
    ap.add_argument("--max-tenants", type=int, default=0, help="smoke runs only")
    a = ap.parse_args()
    {"fetch": fetch, "prep": prep, "embed": load, "run": run}[a.step](a)


if __name__ == "__main__":
    main()
