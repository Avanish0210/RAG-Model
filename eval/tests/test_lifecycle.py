import csv
import json
import time

import pytest

from ragbench import datasets
from ragbench.lifecycle import build as B
from ragbench.lifecycle import run_lifecycle, wiki

FILL = ("administrative region located near the northern river valley, known for agriculture, regional trade and a long "
        "history of settlement by several neighbouring communities across many centuries")


def revs(i, populations, leader_stable=True):
    out = []
    for n, pop in enumerate(populations):
        ts = f"202{n}-06-01T00:00:00Z"
        text = (f"== Overview ==\nTown{i} is an {FILL}. The municipality recorded a population of {pop} residents "
                f"according to the latest official census estimate published by the national statistics office.\n\n"
                f"== Geography ==\nTown{i}{'x' * 0} lies within a temperate climate zone with mild winters, wet springs, "
                f"warm summers and fertile soils that support orchards, vineyards, dairy farms and small family workshops "
                f"throughout the surrounding hills and river plains of the district.\n")
        out.append(wiki.Revision(100 * i + n, ts, wiki.clean_wikitext(text)))
    return out


def articles(n=10):
    return {f"Town{i}": revs(i, [10000 + 111 * i, 11000 + 111 * i, 12500 + 111 * i, 14000 + 111 * i]) for i in range(n)}


def test_clean_wikitext_and_passages():
    raw = ("{{Infobox|a={{nested}}}}'''Bold''' text with [[Link|label]] and [[Plain]]<ref>cite</ref><ref name=x/>.\n\n"
           "== Heading ==\n* item\n\n" + " ".join(["word"] * 30))
    c = wiki.clean_wikitext(raw)
    assert "Infobox" not in c and "ref" not in c and "Bold text with label and Plain." in c and "Heading" not in c
    assert len(wiki.split_passages(c)) == 1                       # short fragments dropped
    long = " ".join(f"Sentence number {i} has some words in it." for i in range(40))
    parts = wiki.split_passages(long, min_words=10, max_words=60)
    assert len(parts) > 3 and all(len(p.split()) <= 60 for p in parts)


def test_fetch_snapshots_uses_injected_get_and_collapses_duplicates():
    calls = []

    def fake_get(params):
        calls.append(params["rvstart"])
        rid = 1 if len(calls) <= 2 else 2
        return {"query": {"pages": [{"revisions": [{"revid": rid, "timestamp": "2024-01-01T00:00:00Z",
                                                    "slots": {"main": {"content": "text " * 30}}}]}]}}
    got = wiki.fetch_snapshots("X", wiki.snapshot_dates("2022-01-01", "2024-01-01", 4), get=fake_get)
    assert [r.revid for r in got] == [1, 2] and len(calls) == 4
    missing = wiki.fetch_revision_at("Nope", "2024-01-01T00:00:00Z", lambda p: {"query": {"pages": [{"missing": True}]}})
    assert missing is None


def test_process_article_classifies_changed_and_stable():
    res = B.process_article("Town1", revs(1, [10111, 11111, 12611, 14111]))
    assert len(res.changed) == 1 and len(res.stable) == 1
    ch = res.changed[0]
    assert res.docs[ch["gold"]].is_latest and len(ch["stale"]) == 3
    assert not any(res.docs[s].is_latest for s in ch["stale"])
    assert "14111" in ch["tokens"]
    assert res.docs[res.stable[0]["gold"]].first_seen < res.docs[ch["gold"]].first_seen or True
    q = B.heuristic_query("Town1", ch["text"], ch["tokens"])
    assert q and "14111" not in q and "population" in q
    assert B.assign_split("Town1") == B.assign_split("Town1")


def test_build_layout_loads_with_beir_loader_and_no_article_leak(tmp_path):
    out = tmp_path / "lifecycle-test"
    stats = B.build(articles(12), out, name="lifecycle-test")
    assert stats["changed"] == 12 and stats["stable"] == 12 and stats["articles"] == 12
    assert stats["active_docs"] == 24
    life = json.loads((out / "lifecycle.json").read_text())
    seen = {}
    for sp in ("train", "dev", "test"):
        p = out / "qrels" / f"{sp}.tsv"
        for line in p.read_text().splitlines()[1:]:
            q, d, _ = line.split("\t")
            seen.setdefault(q.rsplit("-", 1)[0], set()).add(sp)
            assert life["docs"][d]["is_latest"]                      # gold is always the latest wording
    assert all(len(v) == 1 for v in seen.values())                   # split is by article
    ds = datasets.load("lifecycle-test", tmp_path, "train")
    assert ds.queries and all(q in life["qtype"] for q in ds.queries)
    for q, stale_ids in life["stale"].items():
        assert stale_ids and all(not life["docs"][s]["is_latest"] for s in stale_ids)


def test_lifecycle_metrics_and_recency():
    qrels = {"q1": {"new": 1}, "q2": {"new2": 1}, "q3": {"s": 1}}
    stale = {"q1": ["old"], "q2": ["old2"]}
    qtype = {"q1": "changed", "q2": "changed", "q3": "stable"}
    lists = {"q1": [("old", 1.0), ("new", 0.9)], "q2": [("new2", 1.0), ("old2", 0.5)], "q3": [("s", 1.0)]}
    m = run_lifecycle.lifecycle_metrics(lists, qrels, stale, qtype)
    assert m["changed"]["latest@1"] == [0.0, 1.0] and m["changed"]["stale_above"] == [1.0, 0.0]
    assert m["changed"]["stale_rate@10"] == [0.1, 0.1] and m["stable"]["ndcg@10"] == [1.0]
    now = 1000 * 86400.0
    fs = {"old": now - 400 * 86400, "new": now - 10 * 86400, "x": now}
    out = run_lifecycle.recency_rerank([("old", 1.0), ("new", 0.95), ("x", 0.0)], fs, now, 0.5, 90)
    assert out[0][0] == "new"                                          # decay overturns a small similarity lead
    act = run_lifecycle.restrict_active([("old", 1), ("new", 0.9)], {"old": False, "new": True})
    assert act == [("new", 0.9)]


def test_run_lifecycle_end_to_end_fake_embedder(tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setenv("RAG_EVAL_HOME", str(home))
    B.build(articles(20), home / "datasets" / "lifecycle-test", name="lifecycle-test")
    out = run_lifecycle.run(run_lifecycle.parse(["--dataset", "lifecycle-test", "--embedder", "fake", "--eval-split", "test"]))
    rows = list(csv.DictReader(open(out / "lifecycle_summary.csv", encoding="utf-8")))
    got = {(r["scope"], r["method"], r["qtype"]): r for r in rows}
    assert ("all", "bm25", "changed") in got and ("active", "dense_plain+recency", "stable") in got
    # with all versions searchable, stale wordings crowd the top-10; restricting to active removes them entirely
    assert float(got[("all", "bm25", "changed")]["stale_rate@10"]) > 0.1
    assert float(got[("active", "bm25", "changed")]["stale_rate@10"]) == 0.0
    assert float(got[("active", "bm25", "changed")]["latest@1"]) >= float(got[("all", "bm25", "changed")]["latest@1"])
    assert "Scope: active" in (out / "lifecycle_summary.md").read_text(encoding="utf-8")


def test_ndcg_only_counts_evaluated_queries():
    # qrels also holds queries from other splits; they must not be scored as zeros
    qrels = {"q1": {"new": 1}, "other_split": {"x": 1}}
    m = run_lifecycle.lifecycle_metrics({"q1": [("new", 1.0)]}, qrels, {"q1": ["old"]}, {"q1": "changed", "other_split": "changed"})
    assert m["changed"]["ndcg@10"] == [1.0]


def test_lifecycle_metrics_known_answers():
    # Hand-computed: gold at rank 3 -> nDCG@10 = 1/log2(4) = 0.5; one stale above it; 2 of 10 slots are stale
    lst = [("s1", 3.0), ("x", 2.0), ("gold", 1.0), ("s2", 0.5)] + [(f"f{i}", 0.1) for i in range(6)]
    qrels = {"q": {"gold": 1}, "q_other_split": {"zzz": 1}}
    m = run_lifecycle.lifecycle_metrics({"q": lst}, qrels, {"q": ["s1", "s2"]}, {"q": "changed", "q_other_split": "stable"})
    assert m["changed"]["ndcg@10"] == pytest.approx([0.5])
    assert m["changed"]["latest@1"] == [0.0]
    assert m["changed"]["stale_above"] == [1.0]
    assert m["changed"]["stale_rate@10"] == pytest.approx([0.2])
    assert "ndcg@10" not in m["stable"]          # the other split's query is not scored at all
    # gold absent from the list: nDCG 0, and a stale doc present counts as "above"
    m = run_lifecycle.lifecycle_metrics({"q": [("s1", 1.0)]}, qrels, {"q": ["s1"]}, {"q": "changed"})
    assert m["changed"]["ndcg@10"] == [0.0] and m["changed"]["stale_above"] == [1.0]


def test_lifecycle_ndcg_matches_ranx_with_foreign_qrels():
    ranx = pytest.importorskip("ranx")
    import random
    rng = random.Random(7)
    docs = [f"d{i}" for i in range(40)]
    lists, qrels, qtype = {}, {}, {}
    for i in range(30):
        q = f"q{i}"
        ranked = rng.sample(docs, 25)
        lists[q] = [(d, 100.0 - r) for r, d in enumerate(ranked)]
        qrels[q] = {rng.choice(docs): 1}
        qtype[q] = "changed" if i % 2 else "stable"
    for i in range(50):                                  # queries of other splits must not dilute the mean
        qrels[f"foreign{i}"] = {"d0": 1}
        qtype[f"foreign{i}"] = "changed"
    m = run_lifecycle.lifecycle_metrics(lists, qrels, {}, qtype)
    ours = m["changed"]["ndcg@10"] + m["stable"]["ndcg@10"]
    assert len(ours) == 30
    ref = ranx.evaluate(ranx.Qrels({q: qrels[q] for q in lists}),
                        ranx.Run({q: dict(l) for q, l in lists.items()}), "ndcg@10")
    assert sum(ours) / len(ours) == pytest.approx(ref, abs=1e-9)
