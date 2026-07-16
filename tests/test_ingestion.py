"""Content-hash dedupe and fixture loading."""

from src import db, ingestion


def test_content_hash_deterministic():
    assert ingestion.content_hash("a", "b") == ingestion.content_hash("a", "b")
    assert ingestion.content_hash("a", "b") != ingestion.content_hash("a", "c")


def test_add_change_dedupes_identical(seeded_db):
    first = ingestion.add_change("T", "S", "R", "src", "https://x", db.now())
    second = ingestion.add_change("T", "S", "R", "src", "https://x", db.now())
    assert first is not None
    assert second is None


def test_add_change_different_raw_text_is_new(seeded_db):
    first = ingestion.add_change("T", "S", "raw one", "src", "https://x", db.now())
    second = ingestion.add_change("T", "S", "raw two", "src", "https://x", db.now())
    assert first is not None
    assert second is not None
    assert first != second


def test_demo_fixtures_idempotent(seeded_db):
    assert ingestion.load_demo_fixtures() > 0
    assert ingestion.load_demo_fixtures() == 0
