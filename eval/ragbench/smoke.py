"""Pre-flight check: python -m ragbench.smoke  (Ollama, GPU use, Postgres, folders)."""
from __future__ import annotations

import sys
import time

import requests

from . import config


def check(label, fn):
    try:
        msg = fn()
        print(f"[ OK ] {label}: {msg}")
        return True
    except Exception as e:
        print(f"[FAIL] {label}: {e}")
        return False


def main() -> int:
    ok = True
    ok &= check("results folder", lambda: str(config.home()))

    def ollama():
        r = requests.get(f"{config.OLLAMA_URL}/api/tags", timeout=5).json()
        names = [m["name"] for m in r.get("models", [])]
        if config.EMBED_MODEL not in names and config.EMBED_MODEL.split(":")[0] not in [n.split(":")[0] for n in names]:
            raise RuntimeError(f"model {config.EMBED_MODEL} not found. Run: ollama pull {config.EMBED_MODEL}   (have: {names})")
        return f"{len(names)} models installed"
    ok &= check("Ollama reachable + embedding model", ollama)

    def embed():
        t = time.time()
        r = requests.post(f"{config.OLLAMA_URL}/api/embed",
                          json={"model": config.EMBED_MODEL, "input": ["hello world", "retrieval augmented generation"]}, timeout=120)
        r.raise_for_status()
        vecs = r.json()["embeddings"]
        return f"{len(vecs)} vectors of dim {len(vecs[0])} in {time.time() - t:.1f}s (expect dim 768)"
    ok &= check("embedding call", embed)

    def gpu():
        ps = requests.get(f"{config.OLLAMA_URL}/api/ps", timeout=5).json().get("models", [])
        if not ps:
            return "no model loaded right now"
        return "; ".join(f"{m['name']}: {m.get('size_vram', 0) / 1e9:.2f} GB in VRAM of {m.get('size', 0) / 1e9:.2f} GB"
                         for m in ps) + "   (0 GB in VRAM means it is running on CPU)"
    check("Ollama GPU usage", gpu)

    def pg():
        import psycopg
        with psycopg.connect(config.PG_DSN, connect_timeout=5) as c:
            v = c.execute("select version()").fetchone()[0].split(",")[0]
            has_vec = c.execute("select count(*) from pg_available_extensions where name='vector'").fetchone()[0]
        return f"{v}; pgvector available: {bool(has_vec)}  (set PGPASSWORD if asked for a password)"
    check("Postgres (only needed for --with-pg)", pg)
    print("\nAll required checks passed." if ok else "\nFix the [FAIL] lines above, then run again.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
