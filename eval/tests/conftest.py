import json
import random
from pathlib import Path

import pytest

TOPICS = {
    "cardio": "heart cardiac artery blood pressure myocardial infarction stent angina".split(),
    "neuro": "brain neuron synapse cortex dopamine cognitive hippocampus memory".split(),
    "oncol": "tumor cancer chemotherapy metastasis carcinoma biopsy oncogene radiation".split(),
    "genom": "gene genome sequencing mutation allele chromosome expression transcription".split(),
}
COMMON = "study results patients showed significant analysis effect observed group method".split()


def make_synth(root: Path, name="synth", docs_per_topic=30, seed=1):
    rng = random.Random(seed)
    base = root / name
    (base / "qrels").mkdir(parents=True)
    corpus, queries, qrels = [], [], {"train": [], "test": []}
    docs_by_topic = {t: [] for t in TOPICS}
    for t, words in TOPICS.items():
        for i in range(docs_per_topic):
            did = f"{t}-{i}"
            uid = f"uid{t}{i}"
            text = " ".join(rng.choices(words, k=18) + rng.choices(COMMON, k=14) + [uid + "alpha", uid + "beta"])
            corpus.append({"_id": did, "title": f"{t} paper {i}", "text": text})
            docs_by_topic[t].append(did)
    qn = 0
    for split in ("train", "test"):
        for t, words in TOPICS.items():
            for target in rng.sample(docs_by_topic[t], 8):
                qid = f"q{qn}"; qn += 1
                uid = "uid" + target.replace("-", "")
                queries.append({"_id": qid, "text": f"{rng.choice(words)} {uid}alpha {uid}beta"})
                qrels[split].append((qid, target, 2))
    (base / "corpus.jsonl").write_text("\n".join(json.dumps(c) for c in corpus), encoding="utf-8")
    (base / "queries.jsonl").write_text("\n".join(json.dumps(q) for q in queries), encoding="utf-8")
    for split, rows in qrels.items():
        (base / "qrels" / f"{split}.tsv").write_text(
            "query-id\tcorpus-id\tscore\n" + "\n".join(f"{q}\t{d}\t{s}" for q, d, s in rows), encoding="utf-8")
    return base


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("RAG_EVAL_HOME", str(tmp_path / "home"))
    (tmp_path / "home" / "datasets").mkdir(parents=True)
    make_synth(tmp_path / "home" / "datasets")
    return tmp_path / "home"
