"""Paths and service settings. Everything is overridable with environment variables."""
from __future__ import annotations

import os
from pathlib import Path


def home() -> Path:
    """Root folder for datasets, embedding caches and results."""
    env = os.environ.get("RAG_EVAL_HOME")
    path = Path(env) if env else Path(__file__).resolve().parents[1] / "RAG-Research"
    path.mkdir(parents=True, exist_ok=True)
    return path


def subdir(*parts: str) -> Path:
    path = home().joinpath(*parts)
    path.mkdir(parents=True, exist_ok=True)
    return path


OLLAMA_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
EMBED_MODEL = os.environ.get("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text:latest")
# Password comes from the PGPASSWORD environment variable (libpq), never from code.
PG_DSN = os.environ.get("BENCH_PG_DSN", "postgresql://postgres@localhost:5433/rag_database")
PG_SCHEMA = os.environ.get("BENCH_PG_SCHEMA", "bench")
