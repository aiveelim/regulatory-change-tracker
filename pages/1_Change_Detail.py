"""Change detail: source text, tiered assessment, alignment, gaps, tasks, audit."""

import streamlit as st

from src import access, alignment, assessment, db, matching, workflow
from src.app_common import bootstrap, severity_badge, sidebar, status_label

bootstrap()
actor = sidebar()
can_lifecycle = access.can(actor, "manage_lifecycle")
can_controls = access.can(actor, "confirm_controls")
can_routing = access.can(actor, "confirm_routing")
can_recs = access.can(actor, "manage_recommendations")
can_waive = access.can(actor, "waive_task")
can_run = access.can(actor, "run_assessment")
can_update = access.can(actor, "update_task")
can_add_task = access.can(actor, "add_task")

st.caption(
    "**Workflow step 2 of 4 · Work on a change** - assess, align and remediate one "
    "regulatory change end to end. Open a change from the Triage inbox, or pick one below."
)

changes = db.q("SELECT id, title FROM changes ORDER BY created_at DESC")
if not changes:
    st.info("No changes yet - poll sources or add one from the Inbox.")
    st.stop()

# Always offer the picker so users can switch between changes at any time.
options = {c["title"]: c["id"] for c in changes}
ids = list(options.values())
current_id = st.session_state.get("selected_change")
default_index = ids.index(current_id) if current_id in ids else 0
picked = st.selectbox("Select a change", list(options), index=default_index)
change_id = options[picked]
st.session_state["selected_change"] = change_id

rows = db.q("SELECT * FROM changes WHERE id = ?", [change_id])
if not rows:
    st.error("Change not found.")
    st.stop()
change = rows[0]

st.title(change["title"])
# Only render feed-supplied URLs as links when they use a safe scheme.
url = change["source_url"] or ""
source_part = f" · [source]({url})" if url.startswith(("http://", "https://")) else ""
st.markdown(f"{status_label(change['status'])} · {severity_badge(change['priority'])}{source_part}")

# ---- Lifecycle actions -------------------------------------------------------
progress = workflow.change_progress(change_id)
next_states = workflow.ALLOWED_TRANSITIONS.get(change["status"], [])
if next_states and can_lifecycle:
    cols = st.columns(len(next_states) + 2)
    for i, ns in enumerate(next_states):
        if cols[i].button(f"Move to {status_label(ns)}", key=f"mv_{ns}"):
            ok, msg = workflow.transition(change_id, ns, actor)
            (st.success if ok else st.error)(msg)
            if ok:
                st.rerun()
elif not can_lifecycle:
    st.caption("Switch to Compliance Lead in the sidebar to manage the change lifecycle.")

tab_src, tab_assess, tab_align, tab_gaps, tab_tasks, tab_audit = st.tabs(
    ["📄 Source", "🧠 Assessment", "🧭 Departments", "🕳️ Gaps & recommendations", "🛠️ Tasks", "📜 Audit trail"]
)

# ---- Source ------------------------------------------------------------------
with tab_src:
    st.subheader("Summary")
    st.write(change["summary"] or "-")
    st.subheader("Full text")
    st.text_area("raw", change["raw_text"] or "", height=300, disabled=True, label_visibility="collapsed")

# ---- Assessment --------------------------------------------------------------
with tab_assess:
    if can_run:
        c1, c2 = st.columns(2)
        if c1.button("▶ Run / refresh Tier 1 (free semantic match)"):
            matching.score_change(change_id)
            st.rerun()
        tier2_label = "▶ Run Tier 2 (LLM)" if assessment.llm_available() else "▶ Run Tier 2 (fixture fallback - no API key)"
        if c2.button(tier2_label):
            with st.spinner("Running Tier 2 assessment..."):
                assessment.run_tier2(change_id, actor)
            st.rerun()

    assessments = db.q(
        "SELECT * FROM assessments WHERE change_id = ? ORDER BY created_at DESC", [change_id]
    )
    if not assessments:
        st.info("Not assessed yet. Run Tier 1 to score this change against the control library.")
    for a in assessments:
        with st.container(border=True):
            st.markdown(
                f"**{a['tier'].upper()}** · {severity_badge(a['severity'])} · model `{a['model_used']}` · "
                f"tokens {a['prompt_tokens'] + a['completion_tokens']}"
            )
            st.write(a["summary"])

    links = db.q(
        """SELECT ac.*, c.code, c.name, d.name AS department FROM assessment_controls ac
           JOIN controls c ON c.id = ac.control_id
           JOIN departments d ON d.id = c.department_id
           WHERE ac.change_id = ? ORDER BY coalesce(ac.combined_score, 0) DESC""",
        [change_id],
    )
    if links:
        st.subheader("Linked controls")
        for link in links:
            with st.container(border=True):
                left, mid, r = st.columns([5, 4, 2])
                score = (
                    f"semantic {link['tier1_score']:.2f} + boost {link['rule_boost']:.2f} = **{link['combined_score']:.2f}**"
                    if link["combined_score"] is not None
                    else "LLM-added"
                )
                left.markdown(f"**{link['code']} - {link['name']}**  \n{link['department']}")
                mid.markdown(f"{score}  \n_{link['rationale']}_")
                status = link["status"]
                if can_controls and status == "suggested":
                    if r.button("✔ Confirm", key=f"cok_{link['id']}"):
                        db.x("UPDATE assessment_controls SET status='confirmed' WHERE id = ?", [link["id"]])
                        db.audit(actor, "assessment_control", link["id"], "control_confirmed", link["code"])
                        st.rerun()
                    if r.button("✖ Reject", key=f"cno_{link['id']}"):
                        db.x("UPDATE assessment_controls SET status='rejected' WHERE id = ?", [link["id"]])
                        db.audit(actor, "assessment_control", link["id"], "control_rejected", link["code"])
                        st.rerun()
                else:
                    r.markdown({"confirmed": "✔ confirmed", "rejected": "✖ rejected"}.get(status, "suggested"))

# ---- Departments -------------------------------------------------------------
with tab_align:
    if can_routing and st.button("▶ Route to departments (embeddings + control inheritance)"):
        alignment.route_departments(change_id, actor)
        st.rerun()
    aligns = db.q(
        """SELECT a.*, d.name AS department, d.compliance_team, d.head FROM alignments a
           JOIN departments d ON d.id = a.department_id
           WHERE a.change_id = ? ORDER BY a.confidence DESC""",
        [change_id],
    )
    if not aligns:
        st.info("No department routing yet. Run Tier 2 assessment and/or the router above.")
    for al in aligns:
        with st.container(border=True):
            left, mid, r = st.columns([4, 5, 2])
            left.markdown(f"**{al['department']}**  \n{al['compliance_team']} · head: {al['head']}")
            mid.markdown(f"confidence {al['confidence']:.2f}  \n_{al['rationale']}_")
            if can_routing and al["status"] == "suggested":
                if r.button("✔ Confirm", key=f"aok_{al['id']}"):
                    alignment.set_alignment_status(al["id"], "confirmed", actor)
                    st.rerun()
                if r.button("✖ Reject", key=f"ano_{al['id']}"):
                    alignment.set_alignment_status(al["id"], "rejected", actor)
                    st.rerun()
            else:
                r.markdown({"confirmed": "✔ confirmed", "rejected": "✖ rejected"}.get(al["status"], "suggested"))

# ---- Gaps & recommendations ---------------------------------------------------
with tab_gaps:
    gaps = db.q(
        """SELECT * FROM gaps WHERE change_id = ?
           ORDER BY CASE severity WHEN 'critical' THEN 0 WHEN 'high' THEN 1
                    WHEN 'medium' THEN 2 ELSE 3 END""",
        [change_id],
    )
    if not gaps:
        st.info("No gaps identified yet. Run the Tier 2 assessment to generate the gap analysis.")

    @st.dialog("Edit recommendation")
    def edit_rec_dialog(rec_id: str, current_desc: str, current_effort: str):
        desc = st.text_area("Recommendation", value=current_desc, height=120)
        effort = st.selectbox(
            "Effort", ["small", "medium", "large"],
            index=["small", "medium", "large"].index(current_effort or "medium"),
        )
        if st.button("Save", type="primary"):
            alignment.edit_recommendation(rec_id, desc, effort, actor)
            st.rerun()

    @st.dialog("Reject recommendation")
    def reject_rec_dialog(rec_id: str):
        reason = st.text_input("Reason for rejection")
        if st.button("Reject", type="primary", disabled=not reason):
            alignment.reject_recommendation(rec_id, reason, actor)
            st.rerun()

    for gap in gaps:
        with st.container(border=True):
            st.markdown(
                f"`{gap['category']}` · {severity_badge(gap['severity'])} · "
                f"{'🔓 open' if gap['status'] == 'open' else '🔒 closed'}"
            )
            st.markdown(f"**Requires:** {gap['requirement']}")
            st.markdown(f"**Current state:** {gap['current_state'] or '-'}")
            req_changes = db.q(
                "SELECT * FROM required_changes WHERE gap_id = ? ORDER BY change_type", [gap["id"]]
            )
            if req_changes:
                st.markdown("**Changes required by this update:**")
                for rc in req_changes:
                    meta = " · ".join(
                        part for part in [
                            rc["regulatory_reference"],
                            f"deadline: {rc['deadline']}" if rc["deadline"] else "",
                        ] if part
                    )
                    st.markdown(
                        f"- `{rc['change_type']}` **{rc['target']}** - {rc['description']}"
                        + (f"  \n  _{meta}_" if meta else "")
                    )
            recs = db.q("SELECT * FROM recommendations WHERE gap_id = ?", [gap["id"]])
            for rec in recs:
                left, r = st.columns([7, 3])
                left.markdown(f"💡 **Recommendation** ({rec['effort']}): {rec['description']}")
                if rec["status"] == "proposed" and can_recs:
                    b1, b2, b3 = r.columns(3)
                    if b1.button("✔", key=f"rok_{rec['id']}", help="Accept and create task"):
                        alignment.accept_recommendation(rec["id"], actor)
                        st.rerun()
                    if b2.button("✏️", key=f"red_{rec['id']}", help="Edit"):
                        edit_rec_dialog(rec["id"], rec["description"], rec["effort"])
                    if b3.button("✖", key=f"rno_{rec['id']}", help="Reject"):
                        reject_rec_dialog(rec["id"])
                else:
                    label = {"converted": "✔ converted to task", "rejected": f"✖ rejected: {rec['reject_reason']}"}
                    r.markdown(label.get(rec["status"], rec["status"]))

# ---- Tasks ---------------------------------------------------------------------
with tab_tasks:
    st.caption(
        f"{progress['tasks_closed']}/{progress['tasks_total']} tasks closed · "
        f"{progress['proposed_recommendations']} recommendation(s) awaiting review"
    )
    tasks = db.q(
        """SELECT t.*, d.name AS department FROM tasks t
           LEFT JOIN departments d ON d.id = t.department_id
           WHERE t.change_id = ? ORDER BY t.created_at""",
        [change_id],
    )

    @st.dialog("Waive task")
    def waive_task_dialog(task_id: str):
        st.caption("Waiving closes the task without doing the work. The reason is recorded in the audit trail.")
        reason = st.text_input("Waive reason (required)")
        if st.button("Waive task", type="primary", disabled=not reason):
            workflow.set_task_status(task_id, "waived", actor, reason)
            st.rerun()

    for t in tasks:
        with st.container(border=True):
            left, mid, r = st.columns([5, 3, 3])
            left.markdown(f"**{t['title']}**  \n{t['description'] or ''}")
            mid.markdown(f"👤 {t['owner']} · {t['department'] or '-'}  \nstatus: `{t['status']}`")
            if can_update:
                # Waiving happens via the Lead-only button below, not the selector.
                options = [s for s in workflow.TASK_STATUSES if s != "waived" or s == t["status"]]
                new_status = r.selectbox(
                    "Set status", options,
                    index=options.index(t["status"]),
                    key=f"ts_{t['id']}", label_visibility="collapsed",
                )
                if new_status != t["status"]:
                    workflow.set_task_status(t["id"], new_status, actor)
                    st.rerun()
            else:
                r.markdown(f"status: `{t['status']}`")
            if can_waive and t["status"] not in ("done", "waived"):
                if r.button("🏳️ Waive", key=f"waive_{t['id']}"):
                    waive_task_dialog(t["id"])

    if can_add_task:
        with st.expander("➕ Add ad-hoc task"):
            title = st.text_input("Task title", key="new_task_title")
            desc = st.text_area("Description", key="new_task_desc")
            owner = st.text_input("Owner", key="new_task_owner")
            if st.button("Create task", disabled=not (title and owner)):
                workflow.create_task(change_id, title, desc, owner, actor)
                st.rerun()

# ---- Audit ---------------------------------------------------------------------
with tab_audit:
    events = db.q(
        """SELECT * FROM audit_events
           WHERE entity_id = ? OR entity_id IN (SELECT id FROM tasks WHERE change_id = ?)
              OR entity_id IN (SELECT id FROM recommendations WHERE change_id = ?)
              OR entity_id IN (SELECT id FROM alignments WHERE change_id = ?)
              OR entity_id IN (SELECT id FROM assessment_controls WHERE change_id = ?)
           ORDER BY ts DESC""",
        [change_id, change_id, change_id, change_id, change_id],
    )
    for e in events:
        st.markdown(f"`{e['ts']:%Y-%m-%d %H:%M:%S}` · **{e['actor']}** · {e['action']} · {e['detail']}")
