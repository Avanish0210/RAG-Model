"""Unattended C3 steps that must survive the chat session dropping: run as a detached process.

    python -m ragbench.c3_pipeline --wait-pids 28204,6276 --stage tune

Keeps Windows from sleeping while it runs (SetThreadExecutionState, the same request a video player makes; no settings
are changed), waits for the embedding job to exit, checks the cache is complete, then runs the stage's commands one by
one. Each command logs to RAG-Research/logs/; a stage that finished is skipped on re-run (marker file).
"""
from __future__ import annotations

import argparse
import ctypes
import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from . import config

PY = sys.executable
DS = "scifact,nfcorpus,arguana,scidocs,fiqa,trec-covid,quora"
ARCTIC_STRATS = ("exact,x_exact_halfvec,hnsw_off_ef40,hnsw_off_ef200,hnsw_strict_ef40,hnsw_strict_ef200,hnsw_relaxed_ef40,"
                 "x_hnsw_strict_ef40_mst100k_mem8,planner_default,partition_default,partial_default,partial_forced")
IQ_STRATS = "exact,hnsw_off_ef40,hnsw_strict_ef40,hnsw_strict_ef200,planner_default,partition_default,partial_default"
DR_STRATS = "exact,x_exact_halfvec,partition_default,partial_default,planner_default,hnsw_strict_ef40"
STAGES = {
    # tuning seed 0, tuning queries only; tau values reuse the same shared table
    "tune": [
        ["--queries", "tune", "--seed", "0", "--zipf", "1.0", "--tau", "5000", "--reps", "2", "--probes", "10"],
        ["--queries", "tune", "--seed", "0", "--zipf", "1.0", "--tau", "1000", "--reps", "2", "--probes", "10",
         "--reuse-table", "--strategies", "partition_default,partition_forced"],
        ["--queries", "tune", "--seed", "0", "--zipf", "1.0", "--tau", "20000", "--reps", "2", "--probes", "10",
         "--reuse-table", "--strategies", "partition_default,partition_forced"],
    ],
    # held-out test queries; 2 seeds x 2 Zipf exponents; tau filled in by select_tau() from the tuning runs
    "final": [
        ["--queries", "report", "--seed", "1", "--zipf", "1.0", "--tau", "{tau}", "--reps", "2", "--probes", "10"],
        ["--queries", "report", "--seed", "2", "--zipf", "1.0", "--tau", "{tau}", "--reps", "2", "--probes", "10"],
        ["--queries", "report", "--seed", "1", "--zipf", "1.2", "--tau", "{tau}", "--reps", "2", "--probes", "10"],
        ["--queries", "report", "--seed", "2", "--zipf", "1.2", "--tau", "{tau}", "--reps", "2", "--probes", "10"],
    ],
    # E12 (pre-registered 2026-12-23): planned arms not yet run, on the same nomic embeddings and tau as "final".
    # Strategies limited to what is new plus exact for pairing; then one run with each dataset as a tenant.
    "supp_nomic": [
        *[["--queries", "report", "--seed", sd, "--zipf", z, "--tau", "1000", "--reps", "2", "--probes", "10",
           "--strategies", "exact,x_exact_halfvec,partition_default,partial_default,partial_forced"]
          for z in ("1.0", "1.2") for sd in ("1", "2")],
        ["--queries", "report", "--tenant-mode", "dataset", "--tau", "1000", "--reps", "2", "--probes", "50"],
    ],
    # E12: second embedder, settings fixed in advance (tau from the nomic tuning, no re-tuning); strategies that
    # added nothing in the nomic runs are dropped (strict_ef100, strict_ef40_mst100k, planner_iter_off, partition_forced)
    "final_arctic": [
        *[["--queries", "report", "--seed", sd, "--zipf", z, "--tau", "1000", "--reps", "2", "--probes", "10",
           "--strategies", ARCTIC_STRATS] for z in ("1.0", "1.2") for sd in ("1", "2")],
        ["--queries", "report", "--tenant-mode", "dataset", "--tau", "1000", "--reps", "2", "--probes", "50"],
    ],
    # E19 (pre-registered 2026-12-24, exploratory): does a better HNSW graph fix what the arctic runs showed?
    # Seed 1 only, both Zipf exponents; B = m32/efc128 (both models), A = m16/efc200 (arctic). Later --model wins.
    "index_quality": [
        *[["--queries", "report", "--seed", "1", "--zipf", z, "--tau", "1000", "--reps", "2", "--probes", "10",
           "--m", m, "--efc", efc, "--strategies", IQ_STRATS, *mod]
          for (m, efc, mod, zs) in (("32", "128", [], ("1.0", "1.2")),
                                    ("32", "128", ["--model", "nomic-embed-text:latest", "--query-variant", "plain"], ("1.0",)),
                                    ("16", "200", [], ("1.0", "1.2")))
          for z in zs],
    ],
    # E23 (pre-registered 2026-12-24): held-out settings for the size-based decision rule (nomic)
    "decision_heldout": [
        ["--queries", "report", "--seed", "3", "--zipf", "1.1", "--tau", "1000", "--reps", "2", "--probes", "10",
         "--strategies", DR_STRATS],
        ["--queries", "report", "--seed", "4", "--zipf", "1.0", "--tau", "1000", "--reps", "2", "--probes", "10",
         "--strategies", DR_STRATS, "--datasets", "scifact,nfcorpus,arguana,scidocs,fiqa,trec-covid"],
    ],
}
STAGE_MODEL = {"index_quality": ("snowflake-arctic-embed:33m", "arctic"), "supp_nomic": ("nomic-embed-text:latest", "plain"), "final_arctic": ("snowflake-arctic-embed:33m", "arctic")}


def select_tau(results_root: Path) -> tuple[int, dict]:
    """Pre-declared rule (docs/research_log.md E7): among tuning runs (seed 0, tune queries), keep tau values whose
    partition_default mean recall@10 is >= 0.99 in every size bucket; pick the lowest p95 latency over all queries;
    if two are within 5% of each other, pick the larger tau (fewer indexes to build and maintain)."""
    import csv
    import numpy as np
    cand = {}
    for run in sorted(results_root.glob("*/manifest.json")):
        m = json.loads(run.read_text(encoding="utf-8"))
        a = m.get("args", {})
        if a.get("queries") != "tune" or a.get("seed") != 0 or not a.get("tau"):
            continue
        rows = [r for r in csv.DictReader(open(run.parent / "per_query.csv", encoding="utf-8"))
                if r["strategy"] == "partition_default" and r["kind"] in ("own", "probe")]
        if not rows:
            continue
        rec = {b: float(np.mean([float(r["recall@10"]) for r in rows if r["bucket"] == b])) for b in {r["bucket"] for r in rows}}
        p95 = float(np.percentile([float(r["latency_ms"]) for r in rows], 95))
        cand[int(a["tau"])] = {"recall_by_bucket": rec, "p95_ms": p95, "ok": bool(min(rec.values()) >= 0.99), "run": run.parent.name}
    ok = {t: c for t, c in cand.items() if c["ok"]} or cand
    best = min(c["p95_ms"] for c in ok.values())
    tau = max(t for t, c in ok.items() if c["p95_ms"] <= best * 1.05)
    return tau, cand


def keep_awake(on: bool):
    if os.name == "nt":
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0))


def pid_alive(pid: int) -> bool:
    out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
    return str(pid) in out


def cache_complete(name: str, model: str = "nomic-embed-text:latest") -> bool:
    from .embed import _slug
    d = config.home() / "cache" / "emb" / name / _slug(model) / "plain"
    if not (d / "meta.json").exists():
        return False
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    need = (meta["n"] + meta["shard_size"] - 1) // meta["shard_size"]
    return len(list(d.glob("shard_*.npy"))) - len(list(d.glob("*.tmp.npy"))) >= need


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wait-pids", default="")
    ap.add_argument("--stage", required=True, help="one stage, or several comma-separated, run in order")
    a = ap.parse_args()
    stages = a.stage.split(",")
    for st in stages:
        if st not in STAGES:
            raise SystemExit(f"unknown stage {st}")
    rc = 0
    for st in stages:
        a.stage = st
        rc = run_stage(a)
        if rc:
            return rc
    return rc


def run_stage(a):
    logs = config.subdir("logs")
    status = logs / f"c3_pipeline_{a.stage}.status"
    say = lambda m: status.open("a", encoding="utf-8").write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {m}\n")
    keep_awake(True)
    try:
        pids = [int(p) for p in a.wait_pids.split(",") if p.strip()]
        say(f"started; waiting for pids {pids}")
        while any(pid_alive(p) for p in pids):
            time.sleep(60)
        model, qvar = STAGE_MODEL.get(a.stage, ("nomic-embed-text:latest", "plain"))
        for name in DS.split(","):
            for attempt in range(3):                       # the embedder died early: resume it from its checkpoint
                if cache_complete(name, model):
                    break
                say(f"cache for {name} incomplete; resuming embedding (attempt {attempt + 1})")
                with open(logs / f"embed_{name}_pipeline.log", "a", encoding="utf-8") as f:
                    subprocess.run([PY, "-u", "-m", "ragbench.embed_beir", "--datasets", name, "--batch-size", "64",
                                    "--model", model, "--workers", "4"],
                                   stdout=f, stderr=subprocess.STDOUT, cwd=Path(__file__).resolve().parents[1])
            if not cache_complete(name, model):
                say(f"ABORT: embedding cache for {name} still incomplete")
                return 1
        steps = STAGES[a.stage]
        if a.stage == "final":
            tune_status = (logs / "c3_pipeline_tune.status").read_text(encoding="utf-8").strip().splitlines()
            if not tune_status or not tune_status[-1].endswith("stage complete"):
                say("ABORT: tuning stage has not completed; not starting final runs")
                return 1
            tau, cand = select_tau(config.home() / "results" / "c3")
            passed = [t for t, c in cand.items() if c["ok"]]
            say(f"selected tau={tau} ({'rule' if passed else 'FALLBACK: no tau met the 0.99 floor in every bucket'}); "
                f"candidates: {json.dumps(cand)}")
            steps = [[x.replace("{tau}", str(tau)) for x in st] for st in steps]
        for i, extra in enumerate(steps):
            done = logs / f"c3_{a.stage}_{i}.done"
            if done.exists():
                continue
            cmd = [PY, "-u", "-m", "ragbench.c3", "--datasets", DS, "--schema", "c3", "--model", model,
                   "--query-variant", qvar, *extra]
            say("running: " + " ".join(cmd[3:]))
            with open(logs / f"c3_{a.stage}_{i}.log", "a", encoding="utf-8") as f:
                rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=Path(__file__).resolve().parents[1]).returncode
            if rc != 0:
                say(f"FAILED step {i} (exit {rc}); see c3_{a.stage}_{i}.log")
                return rc
            done.write_text("ok", encoding="utf-8")
            say(f"step {i} done")
        say("stage complete")
        return 0
    finally:
        keep_awake(False)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:                       # detached process: make crashes visible in the status file
        import traceback
        with open(config.subdir("logs") / "c3_pipeline_crash.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S}\n{traceback.format_exc()}\n")
        raise
