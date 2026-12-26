"""E59: a second question generator that was not fine-tuned on MS MARCO, on the web hosts and the Stack Exchange sites.

    python -m ragbench.calib_gen2 generate --corpus hosts|sites
    python -m ragbench.calib_gen2 run --corpus C --model M --query-variant V      -> results/calib_ms_gen2, results/calib_se_gen2
    python -m ragbench.calib_gen2 stats                                          -> results/transfer/gen2.md

lmqg/t5-base-squad-qag (T5 base, fine-tuned on SQuAD) reads a paragraph and writes "question: .., answer: .. | question: ..". We keep the first question.
Same 200 documents per tenant as the first generator, greedy decoding. Both generators are scored on the same new index builds. No timing: times per tenant and
ef_search come from the runs of E52 and E56.
"""
import argparse
import json
import re

import numpy as np
import pandas as pd

from . import calib_ms, calib_policy as cp, calib_se, config
from .embed import SbertEmbedder, _slug
from .embed_beir import ParallelEmbedder
from .paper_figures_v2 import MODELS, runs
from .transfer import N_PROBE, TARGETS, TOL, load

GEN2, GEN2_REV = "lmqg/t5-base-squad-qag", "fe86eeb90bae7020a02d3807472d76dbb43dad04"
SE_ROOT = calib_se.ROOT
CORPORA = {"hosts": ("msmarco_sites", "calib_ms", calib_ms.ROOT), "sites": ("stackexchange", "calib_se", SE_ROOT)}


def generate(a):
    import torch
    from transformers import AutoTokenizer, T5ForConditionalGeneration
    root = CORPORA[a.corpus][2]
    ids = [json.loads(x)["id"] for x in open(root / "generated.jsonl", encoding="utf-8")]
    want = set(ids)
    text = {d["id"]: d["text"] for d in map(json.loads, open(root / "docs.jsonl", encoding="utf-8")) if d["id"] in want}
    ids.sort(key=lambda i: (len(text[i]), i))                       # similar lengths together, less padding
    tok = AutoTokenizer.from_pretrained(GEN2, revision=GEN2_REV)
    m = T5ForConditionalGeneration.from_pretrained(GEN2, revision=GEN2_REV).to("cuda").eval()
    bad = 0
    with open(root / "generated2.jsonl", "w", encoding="utf-8") as f, torch.inference_mode():
        for i in range(0, len(ids), 64):
            b = ids[i:i + 64]
            e = tok(["generate question and answer: " + text[j] for j in b], truncation=True, max_length=384, padding=True, return_tensors="pt").to("cuda")
            for j, o in zip(b, tok.batch_decode(m.generate(**e, max_new_tokens=64, do_sample=False), skip_special_tokens=True)):
                q = re.match(r"question:\s*(.+?)\s*(?:, answer:|\||$)", o.strip())
                if q and len(q[1]) > 2:
                    f.write(json.dumps({"id": j, "text": q[1]}) + "\n")
                else:
                    bad += 1
    print(f"{len(ids) - bad} questions, {bad} documents without a usable question")


def extra(a, names, pick, srcs):
    calib_ms.add_generated(a, names, pick, srcs)                    # first generator, cached vectors
    r = [json.loads(x) for x in open(calib_se.ROOT / "generated2.jsonl", encoding="utf-8")]
    p = config.subdir("cache", "emb", calib_se.NAME, _slug(a.model)) / f"generated2_{a.query_variant}.npy"
    if not p.exists():
        e = (SbertEmbedder(a.model, a.query_variant) if a.model.startswith("sentence-transformers/")
             else ParallelEmbedder(a.model, config.OLLAMA_URL, a.query_variant, batch_size=64))
        np.save(p, e.embed([x["text"] for x in r], "query"))
    Q, h = np.load(p).astype(np.float32), np.array([x["id"].rsplit("/", 1)[0] for x in r])
    assert len(Q) == len(r)
    for t in pick:
        i = np.flatnonzero(h == names[t])
        assert len(i) >= 100, (names[t], len(i))
        srcs[t]["generated2"] = (Q[i], None, [r[j]["id"] for j in i])


def run(a):
    name, out, root = CORPORA[a.corpus]
    calib_se.NAME, calib_se.OUT, calib_se.ROOT, calib_ms.ROOT, calib_se.EXTRA = name, out + "_gen2", root, root, extra
    if a.corpus == "hosts":
        calib_se.REV, calib_se.RATE, calib_se.SAMPLE_SEED = calib_ms.REV, json.loads((root / "sample.json").read_text())["rate"], calib_ms.SEED
    calib_se.run(a)


def model(folder, r):
    return json.loads((config.subdir("results", folder) / r / "manifest.json").read_text())["args"]["model"]


def stats(a):
    rng, rows, rec = np.random.default_rng(59), [], []
    for lab, old, new in (("hosts", "calib_ms", "calib_ms_gen2"), ("sites", "calib_se_gen", "calib_se_gen2")):
        for m in MODELS:
            _, _, efs, T, L = load(old, runs(old, m)[0])            # L: median ms per tenant and ef of the earlier run
            r = [p.name for p in sorted(config.subdir("results", new).glob("*")) if model(new, p.name) == model(old, runs(old, m)[0])]
            assert len(r) == 1, (new, m, r)
            cp.DIR = new
            M, size, e2 = cp.matrices(r[0])
            assert list(e2) == list(efs)
            E = np.array([np.append(M[t, "own_eval"].mean(0), 1) for t in T])
            i40 = efs.index(40)
            rec.append((lab, m, E[:, i40].mean(), *(np.mean([M[t, s].mean(0)[i40] for t in T]) for s in ("generated", "generated2", "borrowed"))))
            for g in TARGETS:
                for s in ("generated", "generated2", "borrowed"):
                    k = np.array([[cp.choose(cp.sub(M[t, s], N_PROBE, rng), g, rng) for _ in range(200)] for t in T])
                    j = np.arange(len(T))[:, None]
                    rows += [(lab, m, g, s, t, size[t], x, y) for t, x, y in zip(T, (E[j, k] >= g - TOL).mean(1), L[j, k].mean(1))]
    D = pd.DataFrame(rows, columns="corpus model target source tenant size met ms".split())
    text = ["# E59: a second question generator", D.groupby(["corpus", "model", "target", "source"])[["met", "ms"]].mean().unstack().round(3).to_string()]
    b = np.random.default_rng(60)
    for lab in ("hosts", "sites"):
        d = D[D.corpus == lab].groupby(["tenant", "source"])[["met", "ms"]].mean().unstack()
        i = b.integers(0, len(d), (10000, len(d)))
        ci = lambda v: np.percentile(v, [2.5, 97.5]).round(4).tolist()
        big = D[D.corpus == lab].groupby("tenant")["size"].first().nlargest(10).index
        for s in ("generated", "generated2", "borrowed"):
            v = d["met", s].to_numpy()
            c = D[(D.corpus == lab) & (D.source == s)].groupby(["model", "target"]).met.mean()
            text.append(f"{lab}, {s}: met {v.mean():.4f} {ci(v[i].mean(1))}, worst case {c.min():.4f}, cases >= 0.95: {(c >= .95).sum()} of 6, ms {d['ms', s].mean():.3f}, ten largest {d.loc[big, ('met', s)].mean():.4f}")
        x, l = (d["met", "generated2"] - d["met", "generated"]).to_numpy(), d["ms"]
        text.append(f"{lab}: second minus first {x.mean():+.4f} {ci(x[i].mean(1))}; time ratio {l['generated2'].mean() / l['generated'].mean():.3f} {ci(l['generated2'].to_numpy()[i].mean(1) / l['generated'].to_numpy()[i].mean(1))}")
    text.append(pd.DataFrame(rec, columns="corpus model own generated generated2 borrowed".split()).round(3).to_string(index=False) + "\n(mean recall at ef 40 by query source)")
    text = "\n\n".join(text)
    (config.subdir("results", "transfer") / "gen2.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["generate", "run", "stats"])
    ap.add_argument("--corpus", choices=list(CORPORA))
    ap.add_argument("--model")
    ap.add_argument("--query-variant", default="plain")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--timing", action="store_true")
    ap.add_argument("--timing-queries", type=int, default=30)
    ap.add_argument("--max-tenants", type=int, default=0, help="smoke runs only")
    a = ap.parse_args()
    {"generate": generate, "run": run, "stats": stats}[a.step](a)
