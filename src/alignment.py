"""Department routing, gap analysis helpers and recommendation lifecycle."""

from __future__ import annotations

from . import access, db


def _require(actor: str, capability: str, action: str) -> None:
    if not access.can(actor, capability):
        raise PermissionError(f"Only the Compliance Lead can {action}.")


def route_departments(change_id: str, actor: str = "system", top_n: int = 4) -> list[dict]:
    """Suggest departments for a change.

    Combines embedding similarity against department profiles with inheritance
    from confirmed/suggested control links' owning departments. LLM-suggested
    alignments (from Tier 2) already exist as rows; this adds embedding/
    inheritance candidates that the LLM may have missed.
    """
    existing = {
        a["department_id"]
        for a in db.q("SELECT department_id FROM alignments WHERE change_id = ?", [change_id])
    }

    sim_rows = db.q(
        f"""
        SELECT d.id, d.name, d.compliance_team,
               1 - array_cosine_distance(d.embedding, (SELECT embedding FROM changes WHERE id = ?)) AS sim
        FROM departments d
        ORDER BY array_cosine_distance(d.embedding, (SELECT embedding FROM changes WHERE id = ?)) ASC
        LIMIT {int(top_n)}
        """,
        [change_id, change_id],
    )

    inherited = db.q(
        """
        SELECT DISTINCT d.id, d.name, d.compliance_team, c.code
        FROM assessment_controls ac
        JOIN controls c ON c.id = ac.control_id
        JOIN departments d ON d.id = c.department_id
        WHERE ac.change_id = ? AND ac.status != 'rejected'
        """,
        [change_id],
    )
    inherited_by_dep: dict[str, list[str]] = {}
    for r in inherited:
        inherited_by_dep.setdefault(r["id"], []).append(r["code"])

    added = []
    for r in sim_rows:
        if r["id"] in existing or float(r["sim"]) < 0.35:
            continue
        db.x(
            "INSERT INTO alignments VALUES (?, ?, ?, ?, ?, 'suggested')",
            [db.new_id(), change_id, r["id"], round(float(r["sim"]), 3),
             f"Embedding similarity {r['sim']:.2f} against department profile"],
        )
        existing.add(r["id"])
        added.append(r["name"])

    for dep_id, codes in inherited_by_dep.items():
        if dep_id in existing:
            continue
        dep = db.q("SELECT name FROM departments WHERE id = ?", [dep_id])[0]
        db.x(
            "INSERT INTO alignments VALUES (?, ?, ?, ?, ?, 'suggested')",
            [db.new_id(), change_id, dep_id, 0.75,
             f"Owns linked control(s): {', '.join(sorted(codes))}"],
        )
        existing.add(dep_id)
        added.append(dep["name"])

    if added:
        db.audit(actor, "change", change_id, "departments_routed", ", ".join(added))
    return db.q(
        """SELECT a.*, d.name AS department, d.compliance_team FROM alignments a
           JOIN departments d ON d.id = a.department_id WHERE a.change_id = ?
           ORDER BY a.confidence DESC""",
        [change_id],
    )


def set_alignment_status(alignment_id: str, status: str, actor: str) -> None:
    _require(actor, "confirm_routing", "confirm or reject department routing")
    with db.tx():
        db.x("UPDATE alignments SET status = ? WHERE id = ?", [status, alignment_id])
        row = db.q(
            """SELECT a.change_id, d.name, d.compliance_team FROM alignments a
               JOIN departments d ON d.id = a.department_id WHERE a.id = ?""",
            [alignment_id],
        )[0]
        db.audit(actor, "alignment", alignment_id, f"alignment_{status}", row["name"])
        if status == "confirmed":
            change = db.q("SELECT title FROM changes WHERE id = ?", [row["change_id"]])[0]
            db.notify(
                row["name"],
                row["compliance_team"],
                f"Regulatory change assigned to your department: {change['title']}",
                row["change_id"],
            )


def accept_recommendation(rec_id: str, actor: str, due_date=None) -> str:
    """Accept a recommendation and convert it into a pre-assigned task."""
    _require(actor, "manage_recommendations", "accept a recommendation")
    rec = db.q("SELECT * FROM recommendations WHERE id = ?", [rec_id])[0]
    gap = db.q("SELECT * FROM gaps WHERE id = ?", [rec["gap_id"]])[0]

    # Pre-assign to the confirmed department's head (fall back to any suggested one).
    dep = db.q(
        """SELECT d.* FROM alignments a JOIN departments d ON d.id = a.department_id
           WHERE a.change_id = ? AND a.status = 'confirmed' ORDER BY a.confidence DESC LIMIT 1""",
        [rec["change_id"]],
    ) or db.q(
        """SELECT d.* FROM alignments a JOIN departments d ON d.id = a.department_id
           WHERE a.change_id = ? ORDER BY a.confidence DESC LIMIT 1""",
        [rec["change_id"]],
    )
    owner = dep[0]["head"] if dep else "Unassigned"
    dep_id = dep[0]["id"] if dep else None

    # Carry the regulation-driven required changes into the task so the
    # assignee sees exactly what must change and by when.
    task_description = rec["description"]
    req_changes = db.q(
        "SELECT * FROM required_changes WHERE gap_id = ? ORDER BY change_type", [rec["gap_id"]]
    )
    if req_changes:
        lines = []
        for rc in req_changes:
            line = f"- [{rc['change_type']}] {rc['target']}: {rc['description']}"
            if rc["regulatory_reference"]:
                line += f" (ref: {rc['regulatory_reference']})"
            if rc["deadline"]:
                line += f" — deadline: {rc['deadline']}"
            lines.append(line)
        task_description += "\n\nChanges required by the regulatory update:\n" + "\n".join(lines)

    task_id = db.new_id()
    with db.tx():
        db.x(
            """INSERT INTO tasks (id, change_id, gap_id, recommendation_id, title, description,
               owner, department_id, due_date, status, waive_reason, evidence, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', NULL, NULL, ?, ?)""",
            [
                task_id,
                rec["change_id"],
                rec["gap_id"],
                rec_id,
                f"[{gap['category']}] {gap['description'][:80]}",
                task_description,
                owner,
                dep_id,
                due_date,
                db.now(),
                db.now(),
            ],
        )
        db.x("UPDATE recommendations SET status = 'converted' WHERE id = ?", [rec_id])
        db.x("UPDATE gaps SET department_id = COALESCE(department_id, ?) WHERE id = ?", [dep_id, rec["gap_id"]])
        db.audit(actor, "recommendation", rec_id, "accepted_converted", f"task {task_id} assigned to {owner}")
        if dep:
            change = db.q("SELECT title FROM changes WHERE id = ?", [rec["change_id"]])[0]
            db.notify(
                dep[0]["name"],
                dep[0]["compliance_team"],
                f"New remediation task for {owner}: {rec['description'][:120]} (from: {change['title'][:80]})",
                rec["change_id"],
            )
    return task_id


def reject_recommendation(rec_id: str, reason: str, actor: str) -> None:
    _require(actor, "manage_recommendations", "reject a recommendation")
    with db.tx():
        db.x(
            "UPDATE recommendations SET status = 'rejected', reject_reason = ? WHERE id = ?",
            [reason, rec_id],
        )
        rec = db.q("SELECT gap_id FROM recommendations WHERE id = ?", [rec_id])[0]
        open_recs = db.q(
            "SELECT count(*) AS n FROM recommendations WHERE gap_id = ? AND status IN ('proposed','converted')",
            [rec["gap_id"]],
        )[0]["n"]
        if open_recs == 0:
            db.x("UPDATE gaps SET status = 'closed' WHERE id = ?", [rec["gap_id"]])
        db.audit(actor, "recommendation", rec_id, "rejected", reason)


def edit_recommendation(rec_id: str, description: str, effort: str, actor: str) -> None:
    _require(actor, "manage_recommendations", "edit a recommendation")
    with db.tx():
        db.x(
            "UPDATE recommendations SET description = ?, effort = ? WHERE id = ?",
            [description, effort, rec_id],
        )
        db.audit(actor, "recommendation", rec_id, "edited", description[:120])
