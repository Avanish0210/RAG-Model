"""Download BEIR datasets and fill the document-embedding cache (resumable; one shard of 1024 docs at a time).

    python -m ragbench.embed_beir --datasets fiqa,trec-covid,quora --batch-size 256

Same cache layout and settings as the baselines (variant `plain`, max 8000 chars); only the request batch size differs.
"""
from __future__ import annotations

import argparse
import time

from . import config, datasets
from .embed import OllamaEmbedder, _slug, embed_corpus_cached


class SplittingEmbedder(OllamaEmbedder):
    """Large request batches are fast but Ollama sometimes answers 400 for them; halve the batch and retry."""

    def _post(self, batch):
        try:
            return super()._post(batch)
        except RuntimeError:
            if len(batch) == 1:
                raise
            import numpy as np
            h = len(batch) // 2
            return np.vstack([self._post(batch[:h]), self._post(batch[h:])])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", required=True)
    ap.add_argument("--batch-size", type=int, default=256)
    ap.add_argument("--model", default=config.EMBED_MODEL)
    a = ap.parse_args(argv)
    for name in [n.strip() for n in a.datasets.split(",") if n.strip()]:
        t0 = time.time()
        base = datasets.download(name, config.subdir("datasets"))
        corpus = {r["_id"]: r for r in datasets._read_jsonl(base / "corpus.jsonl")}
        ids = sorted(corpus)
        texts = [f"{corpus[d].get('title', '')} {corpus[d].get('text', '')}".strip() for d in ids]
        print(f"{name}: {len(ids)} docs; splits {datasets.available_splits(name, config.subdir('datasets'))}", flush=True)
        emb = SplittingEmbedder(a.model, config.OLLAMA_URL, "plain", batch_size=a.batch_size)
        cache = config.subdir("cache", "emb", _slug(name), _slug(emb.model), "plain")
        embed_corpus_cached(emb, ids, texts, cache, log=lambda s: print(s, flush=True))
        print(f"{name}: done in {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
