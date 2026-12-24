"""E22: stricter, deterministic filters on the lifecycle-v1 candidates (no new LLM calls).

    python -m ragbench.lifecycle.tighten --dev-sheet <AI pre-check xlsx>     # rule check on the 100 v1 sheet items
    python -m ragbench.lifecycle.tighten --count                               # survivors, overall and per split
    python -m ragbench.lifecycle.tighten --write --out lifecycle-v2            # benchmark + blind hand-check sheet

Rules (added to F0-F4 of rebuild_queries; an item must pass all):
- S1 (both types) the question names its subject: it contains a distinctive word of the article title
  (5-letter prefix match, generic words ignored).
- S2 (changed) the old passage states a value: the stale-only answer is not "not stated", and it does not give the
  new value.
- S3 (changed) a real change, not a refinement: the old value is not "not mentioned"; neither value contains the other;
  their numbers differ (number words count as numbers); and it is not a precision-only change (one number each, the new
  one rounding to the old one).
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import random
import re
from pathlib import Path

from .. import config
from .rebuild_queries import contains, norm, not_stated, write_benchmark

GENERIC = {"the", "and", "of", "in", "on", "for", "list", "general", "election", "elections", "world", "cup",
           "season", "league", "championship", "company", "national", "international", "presidential", "parliament",
           "federal", "state", "states", "united", "people", "pandemic", "country", "countries", "territory"}
NUMWORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                       "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
NUMWORDS.update({"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
                 "hundred": 100, "thousand": 1000, "million": 10**6, "billion": 10**9})
SILENT = re.compile(r"^(not (mentioned|stated|specified|given)|no mention|none|n/?a|unknown|nothing)\b", re.I)


def title_words(article: str) -> list[str]:
    ws = [w for w in re.findall(r"[A-Za-z]+", article) if len(w) >= 3 and w.lower() not in GENERIC]
    return ws or [w for w in re.findall(r"[A-Za-z]+", article) if len(w) >= 3]


def names_subject(question: str, article: str) -> bool:
    q = [w.lower() for w in re.findall(r"[A-Za-z]+", question)]
    for t in title_words(article):
        t = t.lower()
        if t.isupper() or len(t) <= 4:
            if t in q:
                return True
        elif any(w[:5] == t[:5] for w in q if len(w) >= 4):
            return True
    return False


def numbers(s: str) -> list[float]:
    out = [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", s or "")]
    out += [float(NUMWORDS[w]) for w in re.findall(r"[a-z]+", (s or "").lower()) if w in NUMWORDS]
    return out


def precision_only(old: str, new: str) -> bool:
    a, b = re.findall(r"\d[\d,]*(?:\.\d+)?", old or ""), re.findall(r"\d[\d,]*(?:\.\d+)?", new or "")
    if len(a) != 1 or len(b) != 1:
        return False
    x, y = float(a[0].replace(",", "")), float(b[0].replace(",", ""))
    dec = len(a[0].split(".")[1]) if "." in a[0] else 0
    return x != y and round(y, dec) == x


def real_change(old: str, new: str) -> tuple[bool, str]:
    if SILENT.match((old or "").strip()):
        return False, "old_silent"
    if contains(new, old) or contains(old, new):
        return False, "refinement"
    na, nb = sorted(numbers(old)), sorted(numbers(new))
    if na and na == nb:
        return False, "same_numbers"
    if precision_only(old, new):
        return False, "precision_only"
    return True, "ok"


def stale_states_value(c: dict) -> bool:
    a = c.get("answer_stale", "")
    return bool(a) and not not_stated(a) and not (contains(a, c["new_value"]) and not contains(c["new_value"], c["old_value"]))


def judge(c: dict) -> tuple[bool, str]:
    if not c["passed"]:
        return False, "v1:" + c["reason"]
    if not names_subject(c["question"], c["article"]):
        return False, "s1_subject"
    if c["type"] == "stable":
        return True, "ok"
    ok, why = real_change(c["old_value"], c["new_value"])
    if not ok:
        return False, "s3_" + why
    if not stale_states_value(c):
        return False, "s2_stale_silent"
    return True, "ok"


def load(dest: Path) -> list[dict]:
    return [json.loads(l) for l in open(dest / "candidates.jsonl", encoding="utf-8")]


def dev_check(cands: list[dict], sheet: Path):
    """Compare the rules with the AI pre-check of the 100 v1 sheet items (development data only)."""
    import openpyxl
    ws = openpyxl.load_workbook(sheet, read_only=True, data_only=True)["check"]
    rows = list(ws.iter_rows(values_only=True))
    hdr = rows[0]
    by = {c["qid"]: c for c in cands}
    tab = collections.Counter()
    for r in rows[1:]:
        r = dict(zip(hdr, r))
        if not r.get("qid"):
            continue
        qs = [k for k in hdr if k and k.startswith("Q") and (r["type"] == "changed" or k.startswith(("Q1", "Q2")))]
        ai_ok = all(str(r[k]).strip().lower().startswith("y") for k in qs)
        ok, why = judge(by[r["qid"]])
        tab[(r["type"], "ai_pass" if ai_ok else "ai_fail", "rule_keep" if ok else "rule_drop")] += 1
    return tab


def count(cands):
    keep = [c for c in cands if judge(c)[0]]
    per = collections.Counter((c["split"], c["type"]) for c in keep)
    reasons = collections.Counter(judge(c)[1] for c in cands if c["passed"] and not judge(c)[0])
    return keep, per, reasons


def write_sheet(keep: list[dict], exclude: set[str], dest: Path, n_each: int = 50, seed: int = 1):
    """Blind sheet: no model guesses (change type, old/new value) so they cannot steer the annotators."""
    rng = random.Random(seed)
    picks = []
    for kind in ("changed", "stable"):
        pool = [c for c in keep if c["type"] == kind and c["qid"] not in exclude]
        rng.shuffle(pool)
        seen, chosen = set(), []
        for c in pool:
            if c["article"] not in seen:
                chosen.append(c)
                seen.add(c["article"])
            if len(chosen) == n_each:
                break
        for c in pool:
            if len(chosen) == n_each:
                break
            if c not in chosen:
                chosen.append(c)
        picks += chosen
    rng.shuffle(picks)
    cols = ["item", "qid", "type", "question", "current_passage", "old_passage",
            "Q1_natural_and_clear (y/n)", "Q2_answered_by_current_passage (y/n)",
            "Q3_old_passage_gives_a_different_answer (y/n, changed only)", "Q4_real_fact_update (y/n, changed only)", "notes"]
    rows = [{"item": i, "qid": c["qid"], "type": c["type"], "question": c["question"], "current_passage": c["gold_text"],
             "old_passage": c.get("stale_text", "")} for i, c in enumerate(picks, 1)]
    dest.mkdir(parents=True, exist_ok=True)
    second = sorted(rows, key=lambda r: hashlib.sha1(r["qid"].encode()).hexdigest())[:50]
    for name, sub in (("handcheck_v2.csv", rows), ("handcheck_v2_second_annotator_50.csv", second)):
        with open(dest / name, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=cols, restval="")
            w.writeheader()
            w.writerows(sub)
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    wb = Workbook()
    for title, sub in (("check", rows), ("second annotator 50", second)):
        ws = wb.active if title == "check" else wb.create_sheet(title)
        ws.title = title
        ws.append(cols)
        for r in sub:
            ws.append([r.get(c, "") for c in cols])
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for j, c in enumerate(cols, 1):
            ws.column_dimensions[ws.cell(1, j).column_letter].width = {"question": 45, "current_passage": 70,
                                                                       "old_passage": 70, "notes": 30}.get(c, 14)
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "E2"
    g = wb.create_sheet("how to check")
    for line in ["Answer y or n in the four Q columns. Leave Q3 and Q4 empty for stable items. Work alone: do not use an AI tool.",
                 "Q1: Is the question natural and clear on its own? It must name its subject (which election, which country...).",
                 "Q2: Does the current passage answer it?",
                 "Q3 (changed): Does the old passage give a DIFFERENT answer to the same question? (Silent old passage = n.)",
                 "Q4 (changed): Is that a real change of fact? Not a rewording, a date format, extra precision, or added detail.",
                 "An item passes when every applicable Q is y. Target: >= 85% pass; second person's 50 items give kappa >= 0.6."]:
        g.append([line])
    g.column_dimensions["A"].width = 120
    wb.save(dest / "handcheck_v2.xlsx")
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", default="lifecycle-v1")
    ap.add_argument("--dev-sheet", default="")
    ap.add_argument("--count", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--out", default="lifecycle-v2")
    a = ap.parse_args(argv)
    src = config.home() / "datasets" / a.src
    cands = load(src)
    if a.dev_sheet:
        for k, v in sorted(dev_check(cands, Path(a.dev_sheet)).items()):
            print(k, v)
    keep, per, reasons = count(cands)
    if a.count or a.write:
        print("kept:", collections.Counter(c["type"] for c in keep), dict(sorted(per.items())))
        print("dropped by new rules:", dict(reasons.most_common()))
    if a.write:
        out = config.home() / "datasets" / a.out
        for c in cands:
            ok, why = judge(c)
            c["passed"], c["reason"] = ok, ("ok" if ok else why)
        write_benchmark(cands, config.home() / "datasets" / "lifecycle-v0", out)
        exclude = {r["qid"] for r in csv.DictReader(open(src / "handcheck" / "handcheck_100.csv", encoding="utf-8-sig"))}
        write_sheet([c for c in cands if c["passed"]], exclude, out / "handcheck")
        print(f"written to {out}")


if __name__ == "__main__":
    main()
