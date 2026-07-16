"""Lifecycle transitions, gates, role enforcement and task/gap coupling."""

import pytest

from src import alignment, db, ingestion, workflow

LEAD = "Compliance Lead"
OWNER = "Control Owner"


def make_change() -> str:
    return ingestion.add_change(
        "Test change", "summary", "raw text", "test-src", "https://example.com/x", db.now(),
        actor="system",
    )


def make_gap(change_id: str) -> str:
    gap_id = db.new_id()
    db.x(
        "INSERT INTO gaps VALUES (?, ?, NULL, 'process', 'high', 'req', 'cur', 'desc', 'open')",
        [gap_id, change_id],
    )
    return gap_id


def make_rec(gap_id: str, change_id: str) -> str:
    rec_id = db.new_id()
    db.x(
        "INSERT INTO recommendations VALUES (?, ?, ?, 'do the thing', 'small', 'proposed', NULL)",
        [rec_id, gap_id, change_id],
    )
    return rec_id


def make_task(change_id: str, gap_id: str | None = None, status: str = "open") -> str:
    task_id = db.new_id()
    db.x(
        """INSERT INTO tasks VALUES (?, ?, ?, NULL, 'title', 'desc', 'owner', NULL, NULL,
           ?, NULL, NULL, ?, ?)""",
        [task_id, change_id, gap_id, status, db.now(), db.now()],
    )
    return task_id


def change_status(change_id: str) -> str:
    return db.q("SELECT status FROM changes WHERE id = ?", [change_id])[0]["status"]


def gap_status(gap_id: str) -> str:
    return db.q("SELECT status FROM gaps WHERE id = ?", [gap_id])[0]["status"]


def test_happy_path_transitions(seeded_db):
    cid = make_change()
    for target in ("triaged", "assessing", "aligning", "remediating", "compliant"):
        ok, msg = workflow.transition(cid, target, LEAD)
        assert ok, msg
    assert change_status(cid) == "compliant"


def test_invalid_transition_blocked(seeded_db):
    cid = make_change()
    ok, _ = workflow.transition(cid, "compliant", LEAD)
    assert not ok
    assert change_status(cid) == "new"


def test_transition_requires_lead(seeded_db):
    cid = make_change()
    ok, msg = workflow.transition(cid, "triaged", OWNER)
    assert not ok
    assert "Compliance Lead" in msg
    assert change_status(cid) == "new"


def test_dismissed_can_reopen(seeded_db):
    cid = make_change()
    assert workflow.transition(cid, "dismissed", LEAD)[0]
    assert workflow.transition(cid, "new", LEAD)[0]


def test_remediating_gate_blocks_on_proposed_recommendations(seeded_db):
    cid = make_change()
    for target in ("triaged", "assessing", "aligning"):
        workflow.transition(cid, target, LEAD)
    gap_id = make_gap(cid)
    rec_id = make_rec(gap_id, cid)

    ok, msg = workflow.transition(cid, "remediating", LEAD)
    assert not ok
    assert "recommendation" in msg

    alignment.reject_recommendation(rec_id, "not applicable", LEAD)
    ok, msg = workflow.transition(cid, "remediating", LEAD)
    assert ok, msg


def test_compliant_gate_blocks_on_open_tasks(seeded_db):
    cid = make_change()
    for target in ("triaged", "assessing", "aligning", "remediating"):
        workflow.transition(cid, target, LEAD)
    task_id = make_task(cid)

    ok, msg = workflow.transition(cid, "compliant", LEAD)
    assert not ok
    assert "task" in msg

    workflow.set_task_status(task_id, "done", OWNER)
    ok, msg = workflow.transition(cid, "compliant", LEAD)
    assert ok, msg


def test_waive_requires_lead_and_reason(seeded_db):
    cid = make_change()
    task_id = make_task(cid)

    with pytest.raises(PermissionError):
        workflow.set_task_status(task_id, "waived", OWNER, "a reason")
    with pytest.raises(ValueError):
        workflow.set_task_status(task_id, "waived", LEAD, "  ")

    workflow.set_task_status(task_id, "waived", LEAD, "duplicate of another task")
    row = db.q("SELECT status, waive_reason FROM tasks WHERE id = ?", [task_id])[0]
    assert row["status"] == "waived"
    assert row["waive_reason"] == "duplicate of another task"


def test_done_closes_gap_only_when_last_open_task(seeded_db):
    cid = make_change()
    gap_id = make_gap(cid)
    t1 = make_task(cid, gap_id)
    t2 = make_task(cid, gap_id)

    workflow.set_task_status(t1, "done", OWNER)
    assert gap_status(gap_id) == "open"

    workflow.set_task_status(t2, "done", OWNER)
    assert gap_status(gap_id) == "closed"


def test_reject_last_recommendation_closes_gap(seeded_db):
    cid = make_change()
    gap_id = make_gap(cid)
    rec_id = make_rec(gap_id, cid)
    alignment.reject_recommendation(rec_id, "already covered", LEAD)
    assert gap_status(gap_id) == "closed"


def test_recommendation_decisions_require_lead(seeded_db):
    cid = make_change()
    gap_id = make_gap(cid)
    rec_id = make_rec(gap_id, cid)

    with pytest.raises(PermissionError):
        alignment.accept_recommendation(rec_id, OWNER)
    with pytest.raises(PermissionError):
        alignment.reject_recommendation(rec_id, "reason", OWNER)
    with pytest.raises(PermissionError):
        alignment.edit_recommendation(rec_id, "new desc", "small", OWNER)
