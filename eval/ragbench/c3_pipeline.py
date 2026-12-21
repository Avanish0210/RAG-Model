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
STAGES = {
    # tuning seed 0, tuning queries only; tau values reuse the same shared table
    "tune": [
        ["--queries", "tune", "--seed", "0", "--zipf", "1.0", "--tau", "5000", "--reps", "2", "--probes", "10"],
        ["--queries", "tune", "--seed", "0", "--zipf", "1.0", "--tau", "1000", "--reps", "2", "--probes", "10",
         "--reuse-table", "--strategies", "partition_default,partition_forced"],
        ["--queries", "tune", "--seed", "0", "--zipf", "1.0", "--tau", "20000", "--reps", "2", "--probes", "10",
         "--reuse-table", "--strategies", "partition_default,partition_forced"],
    ],
}


def keep_awake(on: bool):
    if os.name == "nt":
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0))


def pid_alive(pid: int) -> bool:
    out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
    return str(pid) in out


def cache_complete(name: str) -> bool:
    d = config.home() / "cache" / "emb" / name / "nomic-embed-text_latest" / "plain"
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    need = (meta["n"] + meta["shard_size"] - 1) // meta["shard_size"]
    return len(list(d.glob("shard_*.npy"))) - len(list(d.glob("*.tmp.npy"))) >= need


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wait-pids", default="")
    ap.add_argument("--stage", choices=list(STAGES), required=True)
    a = ap.parse_args()
    logs = config.subdir("logs")
    status = logs / f"c3_pipeline_{a.stage}.status"
    say = lambda m: status.open("a", encoding="utf-8").write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {m}\n")
    keep_awake(True)
    try:
        pids = [int(p) for p in a.wait_pids.split(",") if p.strip()]
        say(f"started; waiting for pids {pids}")
        while any(pid_alive(p) for p in pids):
            time.sleep(60)
        for name in DS.split(","):
            for attempt in range(3):                       # the embedder died early: resume it from its checkpoint
                if cache_complete(name):
                    break
                say(f"cache for {name} incomplete; resuming embedding (attempt {attempt + 1})")
                with open(logs / f"embed_{name}_pipeline.log", "a", encoding="utf-8") as f:
                    subprocess.run([PY, "-u", "-m", "ragbench.embed_beir", "--datasets", name, "--batch-size", "64"],
                                   stdout=f, stderr=subprocess.STDOUT, cwd=Path(__file__).resolve().parents[1])
            if not cache_complete(name):
                say(f"ABORT: embedding cache for {name} still incomplete")
                return 1
        for i, extra in enumerate(STAGES[a.stage]):
            done = logs / f"c3_{a.stage}_{i}.done"
            if done.exists():
                continue
            cmd = [PY, "-u", "-m", "ragbench.c3", "--datasets", DS, "--schema", "c3", *extra]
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
    sys.exit(main())
