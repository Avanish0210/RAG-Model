"""BEIR dataset download and loading."""
from __future__ import annotations

import csv
import json
import random
import zipfile
from dataclasses import dataclass
from pathlib import Path

import requests

BEIR_URL = "https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/{name}.zip"


@dataclass
class Dataset:
    name: str
    split: str
    corpus: dict[str, dict[str, str]]          # doc_id -> {"title", "text"}
    queries: dict[str, str]                    # qid -> text
    qrels: dict[str, dict[str, int]]           # qid -> {doc_id: relevance}

    def doc_text(self, doc_id: str) -> str:
        d = self.corpus[doc_id]
        return f"{d.get('title', '')} {d.get('text', '')}".strip()


def download(name: str, root: Path) -> Path:
    """Download and unzip a BEIR dataset into root/name (skipped if already there)."""
    target = root / name
    if (target / "corpus.jsonl").exists():
        return target
    root.mkdir(parents=True, exist_ok=True)
    zip_path = root / f"{name}.zip"
    url = BEIR_URL.format(name=name)
    print(f"Downloading {url}")
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(zip_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(root)
    zip_path.unlink()
    if not (target / "corpus.jsonl").exists():
        raise FileNotFoundError(f"{target / 'corpus.jsonl'} missing after extracting {url}")
    return target


def _read_jsonl(path: Path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def load_qrels(path: Path) -> dict[str, dict[str, int]]:
    qrels: dict[str, dict[str, int]] = {}
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.reader(f, delimiter="\t")
        header = next(reader)
        if header and header[0] not in ("query-id", "query_id"):  # file without header
            f.seek(0)
            reader = csv.reader(f, delimiter="\t")
        for row in reader:
            if len(row) < 3:
                continue
            qid, did, score = row[0], row[1], int(float(row[2]))
            qrels.setdefault(qid, {})[did] = score
    return qrels


def load(name: str, root: Path, split: str = "test") -> Dataset:
    base = download(name, root)
    corpus = {r["_id"]: {"title": r.get("title", ""), "text": r.get("text", "")}
              for r in _read_jsonl(base / "corpus.jsonl")}
    all_queries = {r["_id"]: r["text"] for r in _read_jsonl(base / "queries.jsonl")}
    qrels_path = base / "qrels" / f"{split}.tsv"
    if not qrels_path.exists():
        raise FileNotFoundError(f"{qrels_path} not found; available: "
                                f"{sorted(p.stem for p in (base / 'qrels').glob('*.tsv'))}")
    qrels = load_qrels(qrels_path)
    # keep only queries that have at least one relevant document and exist in the queries file
    qrels = {q: {d: s for d, s in rel.items() if d in corpus} for q, rel in qrels.items() if q in all_queries}
    qrels = {q: rel for q, rel in qrels.items() if any(s > 0 for s in rel.values())}
    queries = {q: all_queries[q] for q in qrels}
    return Dataset(name, split, corpus, queries, qrels)


def available_splits(name: str, root: Path) -> list[str]:
    return sorted(p.stem for p in (download(name, root) / "qrels").glob("*.tsv"))


def subsample(ds: Dataset, n_docs: int, seed: int = 0, max_queries: int | None = None) -> Dataset:
    """Small corpus for smoke tests: keeps every relevant doc of the kept queries plus random others.

    NEVER report numbers from a subsampled corpus as a benchmark result.
    """
    rng = random.Random(seed)
    qids = sorted(ds.queries)
    if max_queries:
        qids = rng.sample(qids, min(max_queries, len(qids)))
    keep = {d for q in qids for d, s in ds.qrels[q].items() if s > 0}
    others = sorted(set(ds.corpus) - keep)
    rng.shuffle(others)
    keep |= set(others[: max(0, n_docs - len(keep))])
    corpus = {d: ds.corpus[d] for d in sorted(keep)}
    return Dataset(ds.name + f"-sub{n_docs}", ds.split, corpus,
                   {q: ds.queries[q] for q in qids}, {q: ds.qrels[q] for q in qids})
