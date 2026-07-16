"""Tier 1 / Tier 2 persistence: re-runs must preserve human review decisions
and never duplicate control links."""

import pytest
from conftest import fake_embed

from src import assessment, db, ingestion, matching


@pytest.fixture()
def scored_change(seeded_db, monkeypatch):
    monkeypatch.setattr(matching, "embed", fake_embed)
    cid = ingestion.add_change(
        "CASS client money update",
        "client money segregation and acknowledgement letters",
        "client asset reconciliation requirements",
        "test-src",
        "https://example.com/cass",
        db.now(),
        fixture_key="cass_update",  # canned Tier 2 result with links, gaps and recs
    )
    matching.score_change(cid)
    return cid


def links_for(change_id: str) -> list[dict]:
    return db.q("SELECT * FROM assessment_controls WHERE change_id = ?", [change_id])


def duplicate_controls(change_id: str) -> list[dict]:
    return db.q(
        """SELECT control_id, count(*) AS n FROM assessment_controls
           WHERE change_id = ? GROUP BY control_id HAVING count(*) > 1""",
        [change_id],
    )


def test_tier1_produces_suggestions(scored_change):
    links = links_for(scored_change)
    assert links
    assert all(link["status"] == "suggested" for link in links)
    assert duplicate_controls(scored_change) == []


def test_tier1_rerun_preserves_reviewed_links(scored_change):
    links = links_for(scored_change)
    confirmed = links[0]
    rejected = links[1]
    db.x("UPDATE assessment_controls SET status = 'confirmed' WHERE id = ?", [confirmed["id"]])
    db.x("UPDATE assessment_controls SET status = 'rejected' WHERE id = ?", [rejected["id"]])

    matching.score_change(scored_change)

    after = {link["control_id"]: link for link in links_for(scored_change)}
    assert after[confirmed["control_id"]]["status"] == "confirmed"
    assert after[rejected["control_id"]]["status"] == "rejected"
    assert duplicate_controls(scored_change) == []


def test_tier2_fixture_persists_without_duplicates(scored_change, monkeypatch):
    monkeypatch.setattr(assessment, "llm_available", lambda: False)
    assessment.run_tier2(scored_change, "system")

    assert duplicate_controls(scored_change) == []
    assert db.q(
        "SELECT * FROM recommendations WHERE change_id = ? AND status = 'proposed'",
        [scored_change],
    )
    assert db.q("SELECT * FROM gaps WHERE change_id = ?", [scored_change])


def test_tier2_rerun_preserves_reviews_and_replaces_proposals(scored_change, monkeypatch):
    monkeypatch.setattr(assessment, "llm_available", lambda: False)
    assessment.run_tier2(scored_change, "system")

    link = links_for(scored_change)[0]
    db.x("UPDATE assessment_controls SET status = 'confirmed' WHERE id = ?", [link["id"]])
    alignments = db.q("SELECT * FROM alignments WHERE change_id = ?", [scored_change])
    if alignments:
        db.x("UPDATE alignments SET status = 'confirmed' WHERE id = ?", [alignments[0]["id"]])
    n_proposed = len(
        db.q(
            "SELECT * FROM recommendations WHERE change_id = ? AND status = 'proposed'",
            [scored_change],
        )
    )

    assessment.run_tier2(scored_change, "system")

    after = {row["control_id"]: row for row in links_for(scored_change)}
    assert after[link["control_id"]]["status"] == "confirmed"
    assert duplicate_controls(scored_change) == []
    if alignments:
        kept = db.q("SELECT * FROM alignments WHERE id = ?", [alignments[0]["id"]])
        assert kept and kept[0]["status"] == "confirmed"
        # the confirmed department must not be duplicated as a new suggestion
        assert (
            len(
                db.q(
                    "SELECT * FROM alignments WHERE change_id = ? AND department_id = ?",
                    [scored_change, alignments[0]["department_id"]],
                )
            )
            == 1
        )
    n_proposed_after = len(
        db.q(
            "SELECT * FROM recommendations WHERE change_id = ? AND status = 'proposed'",
            [scored_change],
        )
    )
    assert n_proposed_after == n_proposed  # replaced, not accumulated
