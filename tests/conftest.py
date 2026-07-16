"""Shared test fixtures: isolated DuckDB per test, deterministic fake embeddings."""

import sys
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import db, matching  # noqa: E402


def fake_embed(texts: list[str]) -> list[list[float]]:
    """Deterministic per-text vectors so tests never load the real model."""
    out = []
    for t in texts:
        seed = zlib.crc32(t.encode("utf-8"))
        out.append([((seed >> (i % 24)) % 97) / 97.0 + 0.01 for i in range(db.EMBED_DIM)])
    return out


@pytest.fixture()
def seeded_db(tmp_path, monkeypatch):
    """Fresh DuckDB in a temp dir, seeded from the real fixtures with fake embeddings."""
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.duckdb")
    monkeypatch.setattr(db, "_conn", None)
    monkeypatch.setattr(matching, "embed", fake_embed)
    db.seed(fake_embed)
    yield db
    with db._lock:
        if db._conn is not None:
            db._conn.close()
            db._conn = None
