"""Records the environment of a run so results can be reproduced and reported."""
from __future__ import annotations

import datetime
import importlib.metadata as md
import platform
import subprocess
import sys
from pathlib import Path


def _run(cmd: list[str], cwd: Path | None = None) -> str | None:
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=15, check=True).stdout.strip()
    except Exception:
        return None


def collect(args: dict, ollama_url: str | None = None, model: str | None = None) -> dict:
    here = Path(__file__).resolve().parent
    pkgs = {}
    for p in ["numpy", "scipy", "bm25s", "PyStemmer", "requests", "psycopg", "ranx", "sentence-transformers", "torch"]:
        try:
            pkgs[p] = md.version(p)
        except md.PackageNotFoundError:
            pass
    info = {
        "timestamp": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "processor": platform.processor(),
        "packages": pkgs,
        "git_commit": _run(["git", "rev-parse", "HEAD"], here),
        "git_dirty": bool(_run(["git", "status", "--porcelain"], here)),
        "gpu": _run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"]),
        "args": args,
    }
    if ollama_url:
        try:
            import requests
            info["ollama_version"] = requests.get(f"{ollama_url}/api/version", timeout=5).json().get("version")
            tags = requests.get(f"{ollama_url}/api/tags", timeout=5).json().get("models", [])
            info["ollama_models"] = [{"name": m["name"], "digest": m.get("digest"), "size": m.get("size")}
                                     for m in tags if model is None or m["name"] == model or m["model"] == model]
        except Exception as e:
            info["ollama_error"] = str(e)
    return info
