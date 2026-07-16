"""Advance newly loaded demo fixture changes into representative lifecycle stages.

Fixture items may include a `demo` object:

    {
      "status": "in_progress",          # target lifecycle stage
      "reason": "...",                  # not-applicable / transition reason
      "reject_recommendations": 1,      # leave that many as rejected (reviewing+)
      "reject_controls": 1,             # reject that many suggested control links
      "task_statuses": ["open", "done"] # applied in task creation order
    }

Only newly inserted changes are advanced (callers pass change ids from load_demo_fixtures).
"""

from __future__ import annotations

from . import alignment, assessment, db, matching, workflow

DEMO_ACTOR = "Compliance Lead"


def advance_demo_change(change_id: str, demo: dict, actor: str = DEMO_ACTOR) -> None:
    """Walk a change from `new` to the configured target status with related rows."""
    target = demo.get("status") or "new"
    reason = demo.get("reason") or "Demo fixture advancement"

    matching.score_change(change_id)

    if target == "new":
        return

    if target == "not_applicable":
        ok, msg = workflow.transition(change_id, "not_applicable", actor, reason)
        if not ok:
            raise RuntimeError(f"demo not-applicable failed for {change_id}: {msg}")
        return

    _must_transition(change_id, "relevant", actor, reason)
    if target == "relevant":
        return

    _must_transition(change_id, "assessing", actor, reason)
    assessment.run_tier2(change_id, actor)

    reject_controls = int(demo.get("reject_controls") or 0)
    _review_controls(change_id, reject_controls)

    if target == "assessing":
        return

    alignment.route_departments(change_id, actor)
    for row in db.q(
        "SELECT id FROM alignments WHERE change_id = ? AND status = 'suggested'", [change_id]
    ):
        alignment.set_alignment_status(row["id"], "confirmed", actor)

    _must_transition(change_id, "reviewing", actor, reason)

    reject_recs = int(demo.get("reject_recommendations") or 0)
    recs = db.q(
        "SELECT id FROM recommendations WHERE change_id = ? AND status = 'proposed' ORDER BY id",
        [change_id],
    )
    for i, rec in enumerate(recs):
        if i < reject_recs:
            alignment.reject_recommendation(rec["id"], "Out of scope for this firm (demo)", actor)

    if target == "reviewing":
        return

    remaining = db.q(
        "SELECT id FROM recommendations WHERE change_id = ? AND status = 'proposed' ORDER BY id",
        [change_id],
    )
    for rec in remaining:
        alignment.accept_recommendation(rec["id"], actor)

    _must_transition(change_id, "in_progress", actor, reason)
    _apply_task_statuses(change_id, demo.get("task_statuses") or [], actor)

    if target == "in_progress":
        return

    if target != "closed":
        raise ValueError(f"Unsupported demo status '{target}' for change {change_id}")

    for task in db.q("SELECT id, status FROM tasks WHERE change_id = ?", [change_id]):
        if task["status"] not in ("done", "waived"):
            workflow.set_task_status(task["id"], "done", actor, "Completed for demo")
    _must_transition(change_id, "closed", actor, reason)


def _must_transition(change_id: str, to_status: str, actor: str, reason: str) -> None:
    ok, msg = workflow.transition(change_id, to_status, actor, reason)
    if not ok:
        raise RuntimeError(f"demo transition to {to_status} failed for {change_id}: {msg}")


def _review_controls(change_id: str, reject_n: int) -> None:
    links = db.q(
        "SELECT id FROM assessment_controls WHERE change_id = ? AND status = 'suggested' ORDER BY id",
        [change_id],
    )
    for i, link in enumerate(links):
        status = "rejected" if i < reject_n else "confirmed"
        db.x("UPDATE assessment_controls SET status = ? WHERE id = ?", [status, link["id"]])
        db.audit(DEMO_ACTOR, "assessment_control", link["id"], f"control_{status}", "demo review")


def _apply_task_statuses(change_id: str, statuses: list[str], actor: str) -> None:
    if not statuses:
        return
    tasks = db.q(
        "SELECT id, status FROM tasks WHERE change_id = ? ORDER BY created_at, id", [change_id]
    )
    for i, task in enumerate(tasks):
        status = statuses[i] if i < len(statuses) else statuses[-1]
        if status == task["status"]:
            continue
        note = ""
        if status == "done":
            note = "Evidence filed for demo"
        elif status == "waived":
            note = "Residual risk accepted for demo"
        elif status == "blocked":
            note = "Waiting on vendor for demo"
        workflow.set_task_status(task["id"], status, actor, note)
