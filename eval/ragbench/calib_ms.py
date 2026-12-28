"""E52: the calibration experiment on web hosts of MS MARCO v2.1 (real Bing questions; one host = one tenant).

    python -m ragbench.calib_ms count                          # counts per host only, to fix the sampling rate and host list
    python -m ragbench.calib_ms prep --rate R
    python -m ragbench.calib_ms generate                       # doc2query questions, one per sampled document
    python -m ragbench.calib_ms embed|run --model M --query-variant V [--timing]

Own queries of a host: questions whose selected passages all lie on that host. Build, recall and timing are calib_se.run unchanged.
"""
import argparse
import hashlib
import json
from collections import defaultdict
from urllib.parse import urlsplit

import numpy as np

from . import calib_se, config
from .embed import SbertEmbedder, _slug
from .embed_beir import ParallelEmbedder

REV = "a47ee7aae8d7d466ba15f9f0bfac3b3681087b3a"
ROOT = config.subdir("datasets", "msmarco_sites")
MIN_DOCS, MIN_Q, SEED, N_GEN = 1000, 100, 11, 200
GEN, GEN_REV = "doc2query/msmarco-t5-base-v1", "e673dca0dff1f19fda73ac62420eedf0219e692b"


def host(url):
    h = (urlsplit(url).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def read():
    """host -> distinct passages in first-seen order; host -> [(query id, question)]"""
    import pyarrow.parquet as pq
    docs, qs = defaultdict(dict), defaultdict(list)
    files = sorted((ROOT / "raw").glob("*.parquet"))
    assert len(files) == 8, len(files)
    for f in files:
        for b in pq.ParquetFile(f).iter_batches(4096, columns=["passages", "query", "query_id"]):
            for r in b.to_pylist():
                p, sel = r["passages"], set()
                for s, t, u in zip(p["is_selected"], p["passage_text"], p["url"]):
                    h = host(u)
                    if h and t.strip():
                        docs[h].setdefault(t, None)
                        if s:
                            sel.add(h)
                if len(sel) == 1 and r["query"].strip():
                    qs[sel.pop()].append((r["query_id"], r["query"].strip()))
    return docs, qs


def count(a):
    docs, qs = read()
    c = sorted(((len(d), len(qs.get(h, ())), h) for h, d in docs.items()), reverse=True)
    (ROOT / "counts.json").write_text(json.dumps(c))
    for rate in (1, .5, .4, .3, .25, .2, .1):
        k = [round(rate * n) for n, q, _ in c if round(rate * n) >= MIN_DOCS and q >= MIN_Q]
        print(f"rate {rate}: {len(k)} hosts, {sum(k)} docs, largest {max(k, default=0)}")
    print(c[:15])


def prep(a):
    docs, qs = read()
    kept = {}
    with open(ROOT / "docs.jsonl", "w", encoding="utf-8") as fd, open(ROOT / "queries.jsonl", "w", encoding="utf-8") as fq:
        for h in sorted(docs):
            t, n = list(docs[h]), round(a.rate * len(docs[h]))
            if n < MIN_DOCS or len(qs.get(h, ())) < MIN_Q:
                continue
            rng = np.random.default_rng([SEED, int(hashlib.sha1(h.encode()).hexdigest()[:8], 16)])
            for i in sorted(rng.permutation(len(t))[:n]):
                fd.write(json.dumps({"id": f"{h}/{i}", "text": t[i]}) + "\n")
            q = [qs[h][i] for i in rng.permutation(len(qs[h]))[:calib_se.N_CAL + calib_se.N_EVAL]]
            for i, x in q:
                fq.write(json.dumps({"id": f"{h}/{i}", "text": x}) + "\n")
            kept[h] = {"passages": len(t), "docs": n, "questions": len(qs[h]), "queries": len(q)}
    (ROOT / "sample.json").write_text(json.dumps({"revision": REV, "rate": a.rate, "seed": SEED, "hosts": kept}, indent=1))
    print(f"{len(kept)} hosts, {sum(k['docs'] for k in kept.values())} docs, {sum(k['queries'] for k in kept.values())} queries")


def generate(a):
    import torch
    from transformers import AutoTokenizer, T5ForConditionalGeneration
    by = defaultdict(list)
    for x in open(ROOT / "docs.jsonl", encoding="utf-8"):
        d = json.loads(x)
        by[d["id"].rsplit("/", 1)[0]].append(d)
    todo = []
    for h in sorted(by):
        rng = np.random.default_rng([SEED + 1, int(hashlib.sha1(h.encode()).hexdigest()[:8], 16)])
        todo += [by[h][i] for i in rng.choice(len(by[h]), N_GEN, replace=False)]
    tok = AutoTokenizer.from_pretrained(GEN, revision=GEN_REV)
    m = T5ForConditionalGeneration.from_pretrained(GEN, revision=GEN_REV).to("cuda").eval()
    torch.manual_seed(SEED)
    with open(ROOT / "generated.jsonl", "w", encoding="utf-8") as f, torch.inference_mode():
        for i in range(0, len(todo), 64):
            b = todo[i:i + 64]
            e = tok([d["text"] for d in b], truncation=True, max_length=384, padding=True, return_tensors="pt").to("cuda")
            o = m.generate(**e, max_length=64, do_sample=True, top_k=10)
            for d, q in zip(b, tok.batch_decode(o, skip_special_tokens=True)):
                f.write(json.dumps({"id": d["id"], "text": q.strip()}) + "\n")
    print(f"{len(todo)} generated questions")


def add_generated(a, names, pick, srcs):
    r = [json.loads(x) for x in open(ROOT / "generated.jsonl", encoding="utf-8")]
    p = config.subdir("cache", "emb", calib_se.NAME, _slug(a.model)) / f"generated_{a.query_variant}.npy"
    if not p.exists():
        e = (SbertEmbedder(a.model, a.query_variant) if a.model.startswith("sentence-transformers/")
             else ParallelEmbedder(a.model, config.OLLAMA_URL, a.query_variant, batch_size=64))
        np.save(p, e.embed([x["text"] for x in r], "query"))
    Q, h = np.load(p).astype(np.float32), np.array([x["id"].rsplit("/", 1)[0] for x in r])
    assert len(Q) == len(r)
    for t in pick:
        i = np.flatnonzero(h == names[t])
        srcs[t]["generated"] = (Q[i], None, [r[j]["id"] for j in i])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["count", "prep", "generate", "embed", "run"])
    ap.add_argument("--rate", type=float)
    ap.add_argument("--model", default=config.EMBED_MODEL)
    ap.add_argument("--query-variant", default="plain")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--timing", action="store_true")
    ap.add_argument("--timing-queries", type=int, default=30)
    ap.add_argument("--max-tenants", type=int, default=0, help="smoke runs only")
    a = ap.parse_args()
    calib_se.NAME, calib_se.OUT, calib_se.ROOT, calib_se.REV = "msmarco_sites", "calib_ms", ROOT, REV
    calib_se.RATE = json.loads((ROOT / "sample.json").read_text())["rate"] if a.step in ("embed", "run") else None
    calib_se.SAMPLE_SEED, calib_se.EXTRA = SEED, add_generated
    {"count": count, "prep": prep, "generate": generate, "embed": calib_se.load, "run": calib_se.run}[a.step](a)


if __name__ == "__main__":
    main()
