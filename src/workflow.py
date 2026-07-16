"""Change lifecycle: status transitions, task management, closed gating."""

from __future__ import annotations

from . import access, db

LEAD_ROLE = "Compliance Lead"

STATUSES = ["new", "relevant", "assessing", "reviewing", "in_progress", "closed", "not_applicable"]

ALLOWED_TRANSITIONS: dict[str, list[str]] = {
    "new": ["relevant", "not_applicable"],
    "relevant": ["assessing", "not_applicable"],
    "assessing": ["reviewing", "not_applicable"],
    "reviewing": ["in_progress", "not_applicable"],
    "in_progress": ["closed"],
    "closed": [],
    "not_applicable": ["new"],
}

TASK_STATUSES = ["open", "in_progress", "blocked", "done", "waived"]


def transition(change_id: str, to_status: str, actor: str, reason: str = "") -> tuple[bool, str]:
    if not access.can(actor, "manage_lifecycle"):
        return False, "Only the Compliance Lead can change the lifecycle."
    change = db.q("SELECT * FROM changes WHERE id = ?", [change_id])[0]
    current = change["status"]
    if to_status not in ALLOWED_TRANSITIONS.get(current, []):
        return False, f"Cannot move from '{current}' to '{to_status}'."

    if to_status == "in_progress":
        proposed = db.q(
            "SELECT count(*) AS n FROM recommendations WHERE change_id = ? AND status = 'proposed'",
            [change_id],
        )[0]["n"]
        if proposed > 0:
            return False, f"{proposed} recommendation(s) still awaiting review. Accept or reject them first."

    if to_status == "closed":
        open_tasks = db.q(
            "SELECT count(*) AS n FROM tasks WHERE change_id = ? AND status NOT IN ('done','waived')",
            [change_id],
        )[0]["n"]
        if open_tasks > 0:
            return False, f"{open_tasks} task(s) still open. Complete or waive them first."

    with db.tx():
        db.x("UPDATE changes SET status = ? WHERE id = ?", [to_status, change_id])
        db.audit(actor, "change", change_id, f"status_{to_status}", reason)
    return True, f"Moved to {to_status}."


def set_task_status(task_id: str, status: str, actor: str, note: str = "") -> None:
    if status == "waived":
        if not access.can(actor, "waive_task"):
            raise PermissionError("Only the Compliance Lead can waive a task.")
        if not note.strip():
            raise ValueError("A waive reason is required.")
    task = db.q("SELECT * FROM tasks WHERE id = ?", [task_id])[0]
    with db.tx():
        if status == "waived":
            db.x(
                "UPDATE tasks SET status = 'waived', waive_reason = ?, updated_at = ? WHERE id = ?",
                [note, db.now(), task_id],
            )
        elif status == "done":
            db.x(
                "UPDATE tasks SET status = 'done', evidence = COALESCE(?, evidence), updated_at = ? WHERE id = ?",
                [note or None, db.now(), task_id],
            )
            if task["gap_id"]:
                open_siblings = db.q(
                    "SELECT count(*) AS n FROM tasks WHERE gap_id = ? AND id != ? AND status NOT IN ('done','waived')",
                    [task["gap_id"], task_id],
                )[0]["n"]
                if open_siblings == 0:
                    db.x("UPDATE gaps SET status = 'closed' WHERE id = ?", [task["gap_id"]])
        else:
            db.x("UPDATE tasks SET status = ?, updated_at = ? WHERE id = ?", [status, db.now(), task_id])
        db.audit(actor, "task", task_id, f"task_{status}", note)


def assign_task(task_id: str, owner: str, actor: str) -> None:
    db.x("UPDATE tasks SET owner = ?, updated_at = ? WHERE id = ?", [owner, db.now(), task_id])
    db.audit(actor, "task", task_id, "task_assigned", owner)


def create_task(
    change_id: str,
    title: str,
    description: str,
    owner: str,
    actor: str,
    department_id: str | None = None,
    due_date=None,
) -> str:
    task_id = db.new_id()
    db.x(
        """INSERT INTO tasks (id, change_id, gap_id, recommendation_id, title, description, owner,
           department_id, due_date, status, waive_reason, evidence, created_at, updated_at)
           VALUES (?, ?, NULL, NULL, ?, ?, ?, ?, ?, 'open', NULL, NULL, ?, ?)""",
        [task_id, change_id, title, description, owner, department_id, due_date, db.now(), db.now()],
    )
    db.audit(actor, "task", task_id, "task_created", f"assigned to {owner}")
    return task_id


def change_progress(change_id: str) -> dict:
    tasks = db.q(
        "SELECT status, count(*) AS n FROM tasks WHERE change_id = ? GROUP BY status", [change_id]
    )
    counts = {t["status"]: t["n"] for t in tasks}
    total = sum(counts.values())
    closed = counts.get("done", 0) + counts.get("waived", 0)
    proposed_recs = db.q(
        "SELECT count(*) AS n FROM recommendations WHERE change_id = ? AND status = 'proposed'",
        [change_id],
    )[0]["n"]
    return {
        "tasks_total": total,
        "tasks_closed": closed,
        "proposed_recommendations": proposed_recs,
        "ready_for_closed": total > 0 and closed == total,
    }
