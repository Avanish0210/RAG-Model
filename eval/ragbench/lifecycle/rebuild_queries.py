"""Lifecycle query rebuild with an LLM (pre-registered in docs/research_log.md E1 and E17).

    python -m ragbench.lifecycle.rebuild_queries --src lifecycle-v0 --out lifecycle-v1
    python -m ragbench.lifecycle.rebuild_queries --src lifecycle-v0 --out lifecycle-v1 --handcheck-only

Steps per item (qwen3:8b through Ollama, thinking off, temperature 0, seed 0, JSON output):
  changed: the model sees the latest passage (gold) and the most recent stale version. It classifies the change
           (fact_update / rewording / formatting / different_passage). For fact_update it writes one natural question
           whose answer changed, plus the old and new value.
  stable:  the model writes one natural question answered by the passage.
Automatic filters (all must pass):
  F0 (changed) old and new value are both given and differ;
  F1 the question contains neither the old nor the new value (changed);
  F2 the longest word n-gram shared by question and gold is shorter than 5;
  F3 answerable: asked with only the gold passage, the model's answer contains the new value (changed) or the model
     says the passage answers it (stable);
  F4 (changed) asked with only the stale passage, the model gives the old value or says "not stated".
Output: <out>/candidates.jsonl (every item with all fields and filter results), then the BEIR layout for items that
pass, with the v0 qrels/stale/lifecycle metadata, and handcheck/ with a 100-item sheet (50 changed, 50 stable) and a
50-item subset for a second annotator (kappa).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import time
from pathlib import Path

import requests

from .. import config

MODEL = "qwen3:8b"
WORD = re.compile(r"[A-Za-z0-9]+(?:[.,][0-9]+)*")


def llm(prompt: str, url: str, model: str = MODEL, retries: int = 3) -> dict:
    for k in range(retries):
        try:
            r = requests.post(f"{url}/api/chat", json={
                "model": model, "think": False, "format": "json", "stream": False,
                "options": {"temperature": 0, "seed": 0, "num_ctx": 4096},
                "messages": [{"role": "user", "content": prompt}]}, timeout=300)
            r.raise_for_status()
            return json.loads(r.json()["message"]["content"])
        except (requests.RequestException, json.JSONDecodeError, KeyError):
            if k == retries - 1:
                return {}
            time.sleep(2 * (k + 1))
    return {}


P_CHANGED = """You compare two versions of a Wikipedia passage from the article "{article}".

OLD VERSION:
{old}

NEW VERSION:
{new}

1. Classify the main difference as exactly one of:
   "fact_update" (a fact, number, date, name or status changed),
   "rewording" (same facts, different wording),
   "formatting" (only markup, punctuation, missing words or parser artefacts),
   "different_passage" (the two passages are about different things).
2. If and only if it is "fact_update", write ONE natural question a user might ask, whose correct answer is the NEW value
   and was the OLD value before. The question must not contain either value, must name its subject so it is clear on its
   own, and must not copy long phrases from the passage.
Return JSON: {{"change_type": "...", "question": "..." or "", "old_value": "..." or "", "new_value": "..." or ""}}"""

P_STABLE = """Here is a passage from the Wikipedia article "{article}":

{text}

Write ONE natural question a user might ask that this passage answers. Name the subject so the question is clear on its
own, do not copy long phrases from the passage, and do not ask about a number that is likely to change over time.
Return JSON: {{"question": "...", "answer": "..."}}"""

P_ANSWER = """Answer the question using ONLY the passage. If the passage does not state the answer, reply "not stated".

Passage:
{text}

Question: {question}
Return JSON: {{"answer": "..."}}"""


def norm(s: str) -> str:
    return " ".join(WORD.findall((s or "").lower()))


def contains(hay: str, needle: str) -> bool:
    n = norm(needle)
    return bool(n) and f" {n} " in f" {norm(hay)} "


def longest_shared_ngram(a: str, b: str) -> int:
    x, y = norm(a).split(), norm(b).split()
    best, prev = 0, [0] * (len(y) + 1)
    for i in range(1, len(x) + 1):
        cur = [0] * (len(y) + 1)
        for j in range(1, len(y) + 1):
            if x[i - 1] == y[j - 1]:
                cur[j] = prev[j - 1] + 1
                best = max(best, cur[j])
        prev = cur
    return best


def not_stated(ans: str) -> bool:
    a = norm(ans)
    return a in ("", "not stated", "none", "unknown") or "not stated" in a


def process(item: dict, url: str) -> dict:
    out = dict(item)
    if item["type"] == "changed":
        r = llm(P_CHANGED.format(article=item["article"], old=item["stale_text"], new=item["gold_text"]), url)
        out.update({k: str(r.get(k, "") or "") for k in ("change_type", "question", "old_value", "new_value")})
        q = out["question"]
        if out["change_type"] != "fact_update" or not q:
            out.update(f1=None, f2=None, f3=None, f4=None, passed=False, reason=f"change_type={out['change_type'] or 'none'}")
            return out
        if not out["old_value"].strip() or not out["new_value"].strip() or norm(out["old_value"]) == norm(out["new_value"]):
            out.update(f1=None, f2=None, f3=None, f4=None, passed=False, reason="f0")   # no real old -> new change
            return out
        out["f1"] = not (contains(q, out["old_value"]) or contains(q, out["new_value"]))
        out["f2"] = longest_shared_ngram(q, item["gold_text"]) < 5
        a_new = str(llm(P_ANSWER.format(text=item["gold_text"], question=q), url).get("answer", ""))
        a_old = str(llm(P_ANSWER.format(text=item["stale_text"], question=q), url).get("answer", ""))
        out.update(answer_gold=a_new, answer_stale=a_old)
        out["f3"] = (contains(a_new, out["new_value"]) or contains(out["new_value"], a_new)) and not not_stated(a_new)
        out["f4"] = not_stated(a_old) or contains(a_old, out["old_value"]) or contains(out["old_value"], a_old)
        out["f4"] = bool(out["f4"]) and not (contains(a_old, out["new_value"]) and not contains(out["new_value"], out["old_value"]))
    else:
        r = llm(P_STABLE.format(article=item["article"], text=item["gold_text"]), url)
        out.update(question=str(r.get("question", "") or ""), expected_answer=str(r.get("answer", "") or ""))
        q = out["question"]
        if not q:
            out.update(f1=None, f2=None, f3=None, f4=None, passed=False, reason="no question")
            return out
        out["f1"] = True
        out["f2"] = longest_shared_ngram(q, item["gold_text"]) < 5
        a = str(llm(P_ANSWER.format(text=item["gold_text"], question=q), url).get("answer", ""))
        out["answer_gold"] = a
        out["f3"] = not not_stated(a)
        out["f4"] = True
    out["passed"] = bool(out["f1"] and out["f2"] and out["f3"] and out["f4"])
    out["reason"] = ",".join(f for f in ("f1", "f2", "f3", "f4") if not out[f]) or "ok"
    return out


def load_items(src: Path) -> list[dict]:
    corpus = {}
    for line in open(src / "corpus.jsonl", encoding="utf-8"):
        d = json.loads(line)
        corpus[d["_id"]] = d["text"]
    meta = json.loads((src / "lifecycle.json").read_text(encoding="utf-8"))
    gold = {}
    for split in ("train", "dev", "test"):
        for row in csv.DictReader(open(src / "qrels" / f"{split}.tsv", encoding="utf-8"), delimiter="\t"):
            gold[row["query-id"]] = (row["corpus-id"], split)
    items = []
    for line in open(src / "queries.jsonl", encoding="utf-8"):
        q = json.loads(line)
        g, split = gold[q["_id"]]
        it = {"qid": q["_id"], "type": q["type"], "article": q["article"], "split": split, "gold": g,
              "gold_text": corpus[g], "v0_query": q["text"]}
        if q["type"] == "changed":
            st = sorted(meta["stale"][q["_id"]], key=lambda d: meta["docs"][d]["last_seen"])
            it["stale"] = st
            it["stale_latest"] = st[-1]
            it["stale_text"] = corpus[st[-1]]
        items.append(it)
    return items


def write_handcheck(cands: list[dict], dest: Path, seed: int = 0):
    """100 passing items, 50 changed + 50 stable, at most 1 changed and 1 stable per article where possible."""
    rng = random.Random(seed)
    dest.mkdir(parents=True, exist_ok=True)
    picks = []
    for kind in ("changed", "stable"):
        pool = [c for c in cands if c["type"] == kind and c["passed"]]
        rng.shuffle(pool)
        seen, chosen = set(), []
        for c in pool:                                   # first pass: one per article
            if c["article"] not in seen:
                chosen.append(c)
                seen.add(c["article"])
            if len(chosen) == 50:
                break
        for c in pool:                                   # fill up if fewer than 50 articles
            if len(chosen) == 50:
                break
            if c not in chosen:
                chosen.append(c)
        picks += chosen
    rng.shuffle(picks)
    cols = ["item", "qid", "type", "article", "question", "current_passage", "old_passage", "llm_change_type",
            "llm_old_value", "llm_new_value",
            "Q1_natural_and_clear (y/n)", "Q2_answered_by_current_passage (y/n)",
            "Q3_old_passage_gives_old_or_no_answer (y/n, changed only)", "Q4_real_fact_update (y/n, changed only)",
            "notes"]
    rows = []
    for i, c in enumerate(picks, 1):
        rows.append({"item": i, "qid": c["qid"], "type": c["type"], "article": c["article"], "question": c["question"],
                     "current_passage": c["gold_text"], "old_passage": c.get("stale_text", ""),
                     "llm_change_type": c.get("change_type", ""), "llm_old_value": c.get("old_value", ""),
                     "llm_new_value": c.get("new_value", "")})
    for name, sub in (("handcheck_100.csv", rows), ("handcheck_second_annotator_50.csv",
                                                     sorted(rows, key=lambda r: hashlib.sha1(r["qid"].encode()).hexdigest())[:50])):
        with open(dest / name, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=cols, restval="")
            w.writeheader()
            w.writerows(sub)
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font
        wb = Workbook()
        ws = wb.active
        ws.title = "check"
        ws.append(cols)
        for r in rows:
            ws.append([r.get(c, "") for c in cols])
        for cell in ws[1]:
            cell.font = Font(bold=True)
        widths = {"question": 45, "current_passage": 70, "old_passage": 70, "notes": 30}
        for j, c in enumerate(cols, 1):
            ws.column_dimensions[ws.cell(1, j).column_letter].width = widths.get(c, 16)
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "E2"
        guide = wb.create_sheet("how to check")
        for line in [
            "Answer y or n in the four Q columns for each row. Leave Q3 and Q4 empty for stable items.",
            "Q1: Is the question natural, grammatical and clear on its own (it names its subject)?",
            "Q2: Does the current passage answer it?",
            "Q3 (changed): Does the old passage give the old answer, or no answer at all (not the current one)?",
            "Q4 (changed): Is the difference between old and current passage a real change of fact (not a rewording,",
            "    a formatting or parser artefact, or a different passage)?",
            "An item passes when every applicable Q is y. Pre-registered target: >= 85% pass, kappa >= 0.6 on the 50-item subset.",
            "Use notes for anything odd. About 20-30 seconds per item.",
        ]:
            guide.append([line])
        guide.column_dimensions["A"].width = 120
        wb.save(dest / "handcheck_100.xlsx")
    except ImportError:
        pass
    return rows


def write_benchmark(cands: list[dict], src: Path, out: Path):
    passed = [c for c in cands if c["passed"]]
    out.mkdir(parents=True, exist_ok=True)
    (out / "qrels").mkdir(exist_ok=True)
    for name in ("corpus.jsonl", "SOURCES.json"):
        if (src / name).exists():
            (out / name).write_bytes((src / name).read_bytes())
    (out / "queries.jsonl").write_text("\n".join(json.dumps(
        {"_id": c["qid"], "text": c["question"], "type": c["type"], "article": c["article"]}) for c in passed), encoding="utf-8")
    for split in ("train", "dev", "test"):
        (out / "qrels" / f"{split}.tsv").write_text("query-id\tcorpus-id\tscore\n" + "".join(
            f"{c['qid']}\t{c['gold']}\t1\n" for c in passed if c["split"] == split), encoding="utf-8")
    meta = json.loads((src / "lifecycle.json").read_text(encoding="utf-8"))
    keep = {c["qid"] for c in passed}
    meta.update(name=out.name, stale={k: v for k, v in meta["stale"].items() if k in keep},
                qtype={k: v for k, v in meta["qtype"].items() if k in keep},
                qsplit={k: v for k, v in meta["qsplit"].items() if k in keep})
    (out / "lifecycle.json").write_text(json.dumps(meta), encoding="utf-8")
    stats = {"source": src.name, "model": MODEL, "candidates": len(cands), "passed": len(passed),
             "changed_passed": sum(c["type"] == "changed" for c in passed),
             "stable_passed": sum(c["type"] == "stable" for c in passed),
             "per_split": {s: sum(c["split"] == s for c in passed) for s in ("train", "dev", "test")},
             "change_types": {t: sum(c.get("change_type") == t for c in cands if c["type"] == "changed")
                              for t in ("fact_update", "rewording", "formatting", "different_passage", "")},
             "fail_reasons": {r: sum(c["reason"] == r for c in cands) for r in sorted({c["reason"] for c in cands})}}
    (out / "stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    return stats


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="lifecycle-v0")
    ap.add_argument("--out", default="lifecycle-v1")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--handcheck-only", action="store_true")
    a = ap.parse_args(argv)
    src, out = config.home() / "datasets" / a.src, config.home() / "datasets" / a.out
    out.mkdir(parents=True, exist_ok=True)
    cfile = out / "candidates.jsonl"
    done = {}
    if cfile.exists():
        for line in open(cfile, encoding="utf-8"):
            c = json.loads(line)
            done[c["qid"]] = c
    if not a.handcheck_only:
        items = load_items(src)
        if a.limit:
            items = items[: a.limit]
        url = config.OLLAMA_URL.replace("localhost", "127.0.0.1")   # avoid the ::1 connect stall seen on 23 Dec
        t0 = time.time()
        with open(cfile, "a", encoding="utf-8") as f:
            for i, it in enumerate(items, 1):
                if it["qid"] in done:
                    continue
                c = process(it, url)
                done[c["qid"]] = c
                f.write(json.dumps(c) + "\n")
                f.flush()
                if i % 25 == 0:
                    print(f"  {i}/{len(items)} ({time.time() - t0:.0f}s, passed so far "
                          f"{sum(x['passed'] for x in done.values())})", flush=True)
    cands = list(done.values())
    stats = write_benchmark(cands, src, out)
    write_handcheck(cands, out / "handcheck")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
