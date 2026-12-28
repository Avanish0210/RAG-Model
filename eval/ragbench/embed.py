"""Embedding backends and a resumable on-disk cache."""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

import numpy as np
import requests

# nomic-embed-text is trained with task prefixes. "plain" sends raw text (what Spring AI does today).
PREFIXES = {
    "plain": {"doc": "", "query": ""},
    "nomic_prefix": {"doc": "search_document: ", "query": "search_query: "},
    # snowflake-arctic-embed: documents raw, queries with the model card's retrieval instruction
    "arctic": {"doc": "", "query": "Represent this sentence for searching relevant passages: "},
}


def _normalize(m: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(m, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return (m / n).astype(np.float32)


class OllamaEmbedder:
    def __init__(self, model: str, url: str, variant: str = "plain", batch_size: int = 32,
                 timeout: int = 300, max_chars: int = 8000):
        if variant not in PREFIXES:
            raise ValueError(f"variant must be one of {list(PREFIXES)}")
        self.model, self.url, self.variant = model, url.rstrip("/"), variant
        self.batch_size, self.timeout, self.max_chars = batch_size, timeout, max_chars
        self.name = f"ollama:{model}"

    def embed(self, texts: list[str], kind: str) -> np.ndarray:
        prefix = PREFIXES[self.variant][kind]
        out = []
        for i in range(0, len(texts), self.batch_size):
            batch = [prefix + t[: self.max_chars] for t in texts[i:i + self.batch_size]]
            out.append(self._post(batch))
        return _normalize(np.vstack(out))

    def _post(self, batch: list[str]) -> np.ndarray:
        last = None
        for attempt in range(5):
            try:
                r = requests.post(f"{self.url}/api/embed", json={"model": self.model, "input": batch},
                                  timeout=self.timeout)
                r.raise_for_status()
                return np.asarray(r.json()["embeddings"], dtype=np.float32)
            except Exception as e:  # network hiccup, model still loading, etc.
                last = e
                time.sleep(2 ** attempt)
        raise RuntimeError(f"Ollama embedding failed after retries: {last}")


class SbertEmbedder:
    """A local sentence-transformers model at a pinned revision (E49). Never downloads: the files must be in the HF cache."""
    REVISIONS = {"sentence-transformers/msmarco-distilbert-cos-v5": "c598d92e340e735b82e5b73d7db135209b57b4b0"}
    _loaded: dict = {}

    def __init__(self, model: str, variant: str = "plain", batch_size: int = 64, max_chars: int = 8000):
        self.model, self.variant, self.batch_size, self.max_chars = model, variant, batch_size, max_chars
        self.name = f"sbert:{model}"

    def embed(self, texts: list[str], kind: str) -> np.ndarray:
        if self.model not in self._loaded:
            import torch
            from sentence_transformers import SentenceTransformer
            cuda = torch.cuda.is_available()
            m = SentenceTransformer(self.model, revision=self.REVISIONS[self.model], local_files_only=True, device="cuda" if cuda else "cpu")
            self._loaded[self.model] = m.half() if cuda else m
        prefix = PREFIXES[self.variant][kind]
        v = self._loaded[self.model].encode([prefix + t[: self.max_chars] for t in texts], batch_size=self.batch_size,
                                            show_progress_bar=False, convert_to_numpy=True)
        return _normalize(v.astype(np.float32))


class FakeEmbedder:
    """Deterministic hashed bag-of-words vectors. For tests only: has real lexical signal, no semantics."""

    def __init__(self, variant: str = "plain", dim: int = 256):
        self.variant, self.dim, self.name = variant, dim, "fake-hash"
        self.model = f"fake-hash-{dim}"

    def embed(self, texts: list[str], kind: str) -> np.ndarray:
        prefix = PREFIXES[self.variant][kind]
        m = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, t in enumerate(texts):
            for tok in re.findall(r"\w+", (prefix + t).lower()):
                h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
                m[i, h % self.dim] += 1.0
        return _normalize(m)


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", s)


def embed_corpus_cached(embedder, ids: list[str], texts: list[str], cache_dir: Path,
                        shard_size: int = 1024, log=print) -> np.ndarray:
    """Embed documents, saving every shard so a long run can be stopped and resumed."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    ids_hash = hashlib.sha1("\n".join(ids).encode("utf-8")).hexdigest()
    meta_path = cache_dir / "meta.json"
    meta = {"ids_sha1": ids_hash, "n": len(ids), "shard_size": shard_size,
            "model": embedder.model, "variant": embedder.variant}
    if meta_path.exists():
        old = json.loads(meta_path.read_text(encoding="utf-8"))
        if old != meta:
            raise RuntimeError(f"Embedding cache in {cache_dir} was made with different settings/documents. "
                               f"Delete that folder to rebuild. old={old} new={meta}")
    else:
        meta_path.write_text(json.dumps(meta), encoding="utf-8")

    n_shards = (len(ids) + shard_size - 1) // shard_size
    t0, done_docs = time.time(), 0
    for s in range(n_shards):
        path = cache_dir / f"shard_{s:05d}.npy"
        if path.exists():
            continue
        chunk = texts[s * shard_size:(s + 1) * shard_size]
        vecs = embedder.embed(chunk, "doc")
        np.save(path.with_suffix(".tmp.npy"), vecs)
        path.with_suffix(".tmp.npy").replace(path)
        done_docs += len(chunk)
        rate = done_docs / max(time.time() - t0, 1e-9)
        log(f"  embedded shard {s + 1}/{n_shards} ({rate:.1f} docs/s)")
    return np.vstack([np.load(cache_dir / f"shard_{s:05d}.npy") for s in range(n_shards)])
