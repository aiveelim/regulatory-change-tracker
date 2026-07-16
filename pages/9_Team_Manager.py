"""Compliance Team Manager: team overview, QA sampling of work, and managerial info.

A supervisory workspace for the line manager who runs a compliance team. It answers
three questions a manager actually has each day: who is on my team and what are they
carrying, is the work they are closing out actually up to standard (via an independent
random quality-assurance sample), and what needs my attention right now (overdue,
blocked, decisions pending). Read-only by design - it is an oversight lens, not a
place to edit the underlying records.
"""

import random
from datetime import date

import pandas as pd
import streamlit as st

from src import db
from src.app_common import (
    bootstrap,
    open_change,
    severity_badge,
    sidebar,
    status_label,
)

bootstrap()
actor = sidebar()

st.title("👥 Team manager")
st.caption(
    "Supervise a compliance team: live workload by person, an independent random "
    "quality-assurance sample of completed work, and the decisions and blockers that need you today."
)

# ---- Scope: which team am I managing? ------------------------------------------
teams = [r["compliance_team"] for r in db.q(
    "SELECT DISTINCT compliance_team FROM departments ORDER BY compliance_team"
)]
scope = st.selectbox("Team", ["All teams", *teams], key="mgr_team")

SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}

# ---- Data: everything scoped to the selected compliance team -------------------
all_tasks = db.q(
    """SELECT t.*, ch.title AS change_title, d.name AS department,
              d.compliance_team, d.head
       FROM tasks t
       JOIN changes ch ON ch.id = t.change_id
       LEFT JOIN departments d ON d.id = t.department_id"""
)
departments = db.q("SELECT * FROM departments ORDER BY name")
controls = db.q(
    """SELECT co.code, co.name, co.owner, d.name AS department, d.compliance_team
       FROM controls co JOIN departments d ON d.id = co.department_id"""
)


def in_scope(row: dict) -> bool:
    return scope == "All teams" or row.get("compliance_team") == scope


tasks = [t for t in all_tasks if in_scope(t)]
team_departments = [d for d in departments if scope == "All teams" or d["compliance_team"] == scope]
team_controls = [c for c in controls if in_scope(c)]

open_tasks = [t for t in tasks if t["status"] not in ("done", "waived")]
in_progress = [t for t in open_tasks if t["status"] == "in_progress"]
blocked = [t for t in open_tasks if t["status"] == "blocked"]
overdue = [t for t in open_tasks if t["due_date"] and t["due_date"] < date.today()]
completed = [t for t in tasks if t["status"] in ("done", "waived")]

# Recommendations still awaiting a decision on this team's changes (manager unblocks these).
team_change_ids = {t["change_id"] for t in tasks}
pending_recs = [
    r for r in db.q(
        """SELECT r.*, g.severity, g.category, ch.title AS change_title, d.compliance_team
           FROM recommendations r
           JOIN gaps g ON g.id = r.gap_id
           JOIN changes ch ON ch.id = r.change_id
           LEFT JOIN departments d ON d.id = g.department_id
           WHERE r.status = 'proposed'"""
    )
    if scope == "All teams" or r["compliance_team"] == scope or r["change_id"] in team_change_ids
]

# ---- Verdict -------------------------------------------------------------------
who = scope if scope != "All teams" else "the compliance function"
if overdue or blocked:
    bits = []
    if overdue:
        bits.append(f"{len(overdue)} overdue")
    if blocked:
        bits.append(f"{len(blocked)} blocked")
    st.error(
        f"**🔴 {who} has work that is stuck.** " + " · ".join(bits)
        + f" · {len(pending_recs)} decision(s) pending."
    )
elif open_tasks:
    st.warning(
        f"**🟠 {who} is carrying {len(open_tasks)} open task(s).** "
        f"Nothing overdue or blocked - keep it moving and spot-check quality below."
    )
else:
    st.success(
        f"**🟢 {who}'s queue is clear.** "
        f"No open tasks; {len(completed)} item(s) completed to date."
    )

# ---- Managerial snapshot -------------------------------------------------------
st.markdown("#### Team at a glance")
cols = st.columns(6)
members_count = len({*[t["owner"] for t in tasks if t["owner"]],
                     *[d["head"] for d in team_departments],
                     *[c["owner"] for c in team_controls]})
for col, (label, value, help_text) in zip(
    cols,
    [
        ("Team members", members_count, "Distinct owners, department heads and control owners in scope"),
        ("Open tasks", len(open_tasks), None),
        ("In progress", len(in_progress), None),
        ("Blocked", len(blocked), None),
        ("Overdue", len(overdue), "Open tasks past their due date"),
        ("Decisions pending", len(pending_recs), "Recommendations awaiting review on this team's changes"),
    ],
    strict=True,
):
    col.metric(label, value, help=help_text)

# ---- Team roster with per-person workload --------------------------------------
st.markdown("#### Team roster & workload")
st.caption("Each person on the team with their current load. Heads carry remediation tasks; control owners own the controls in scope.")

owner_tasks: dict[str, list[dict]] = {}
for t in tasks:
    if t["owner"]:
        owner_tasks.setdefault(t["owner"], []).append(t)

# Build a per-member view: heads, task owners and control owners across scope.
member_rows: dict[str, dict] = {}
for d in team_departments:
    m = member_rows.setdefault(d["head"], {"Member": d["head"], "Roles": set(), "Departments": set()})
    m["Roles"].add("Department head")
    m["Departments"].add(d["name"])
for c in team_controls:
    m = member_rows.setdefault(c["owner"], {"Member": c["owner"], "Roles": set(), "Departments": set()})
    m["Roles"].add("Control owner")
    m["Departments"].add(c["department"])
for owner in owner_tasks:
    member_rows.setdefault(owner, {"Member": owner, "Roles": set(), "Departments": set()})["Roles"].add("Task owner")

roster = []
for name, m in member_rows.items():
    my = owner_tasks.get(name, [])
    my_open = [t for t in my if t["status"] not in ("done", "waived")]
    roster.append({
        "Member": name,
        "Role(s)": ", ".join(sorted(m["Roles"])) or "-",
        "Department(s)": ", ".join(sorted(d for d in m["Departments"] if d)) or "-",
        "Open": len(my_open),
        "In progress": len([t for t in my_open if t["status"] == "in_progress"]),
        "Blocked": len([t for t in my_open if t["status"] == "blocked"]),
        "Overdue": len([t for t in my_open if t["due_date"] and t["due_date"] < date.today()]),
        "Completed": len([t for t in my if t["status"] in ("done", "waived")]),
        "_load": len(my_open),
    })
roster.sort(key=lambda r: (-r["Overdue"], -r["Blocked"], -r["_load"], r["Member"]))
if roster:
    st.dataframe(
        pd.DataFrame([{k: v for k, v in r.items() if not k.startswith("_")} for r in roster]),
        width="stretch",
        hide_index=True,
    )
    if owner_tasks:
        with st.expander("📈 Open workload by owner and status"):
            df = pd.DataFrame(open_tasks)
            if not df.empty:
                st.bar_chart(df.pivot_table(index="owner", columns="status", aggfunc="size", fill_value=0))
            else:
                st.caption("No open tasks to chart.")
else:
    st.info("No team members resolved for this scope yet.")

# ---- Random quality-assurance sample -------------------------------------------
st.markdown("#### Quality-assurance sample")
st.caption(
    "Independent supervisory review: a random sample of the team's completed and waived work. "
    "Pull a fresh sample, then vouch each item against its evidence. Items missing evidence or a "
    "waive reason are flagged automatically."
)

if not completed:
    st.info("No completed or waived tasks in scope to sample yet.")
else:
    c1, c2, _ = st.columns([2, 2, 6])
    max_n = len(completed)
    sample_size = c1.slider("Sample size", 1, max_n, min(5, max_n), key="mgr_qa_n")
    if "mgr_qa_seed" not in st.session_state:
        st.session_state["mgr_qa_seed"] = 1
    if c2.button("🎲 Draw new sample", width="stretch"):
        st.session_state["mgr_qa_seed"] += 1

    # Deterministic per seed+scope so the sample is stable across reruns until redrawn.
    rng = random.Random(f"{st.session_state['mgr_qa_seed']}:{scope}:{sample_size}")
    sample = rng.sample(completed, sample_size)
    sample.sort(key=lambda t: (t["updated_at"] or t["created_at"]), reverse=True)

    flagged = 0
    for t in sample:
        done_no_evidence = t["status"] == "done" and not (t["evidence"] or "").strip()
        waived_no_reason = t["status"] == "waived" and not (t["waive_reason"] or "").strip()
        is_flag = done_no_evidence or waived_no_reason
        flagged += 1 if is_flag else 0
        with st.container(border=True):
            left, right = st.columns([9, 2])
            badge = "🔴 QA concern" if is_flag else "🟢 evidenced"
            left.markdown(
                f"**{t['title']}**  \n"
                f"{badge} · status `{t['status']}` · 👤 {t['owner'] or 'unassigned'} · "
                f"{t['department'] or '-'}  \n"
                f"_from: {t['change_title'][:80]}_"
            )
            if t["status"] == "done":
                if done_no_evidence:
                    left.markdown("⚠️ **Marked done with no evidence recorded.**")
                else:
                    left.markdown(f"📎 Evidence: {t['evidence']}")
            if t["status"] == "waived":
                if waived_no_reason:
                    left.markdown("⚠️ **Waived with no reason recorded.**")
                else:
                    left.markdown(f"✍️ Waive reason: {t['waive_reason']}")
            if right.button("Open →", key=f"qa_{t['id']}", width="stretch"):
                open_change(t["change_id"])

    if flagged:
        st.warning(f"⚠️ {flagged} of {sample_size} sampled item(s) raised a QA concern - review before sign-off.")
    else:
        st.success(f"✅ All {sample_size} sampled item(s) are properly evidenced.")

# ---- Attention list: overdue, blocked, decisions -------------------------------
st.markdown("#### Needs your attention")
tab_overdue, tab_blocked, tab_recs = st.tabs(
    [f"Overdue ({len(overdue)})", f"Blocked ({len(blocked)})", f"Decisions pending ({len(pending_recs)})"]
)

with tab_overdue:
    if not overdue:
        st.success("Nothing overdue.")
    for t in sorted(overdue, key=lambda t: t["due_date"]):
        left, right = st.columns([9, 2])
        left.markdown(
            f"🔴 **{t['title']}** · due {t['due_date']}  \n"
            f"👤 {t['owner'] or 'unassigned'} · {t['department'] or '-'} · status `{t['status']}`"
        )
        if right.button("Open →", key=f"ov_{t['id']}", width="stretch"):
            open_change(t["change_id"])

with tab_blocked:
    if not blocked:
        st.success("Nothing blocked.")
    for t in blocked:
        left, right = st.columns([9, 2])
        left.markdown(
            f"🚧 **{t['title']}**  \n👤 {t['owner'] or 'unassigned'} · {t['department'] or '-'}  \n"
            f"_from: {t['change_title'][:80]}_"
        )
        if right.button("Open →", key=f"bl_{t['id']}", width="stretch"):
            open_change(t["change_id"])

with tab_recs:
    if not pending_recs:
        st.success("No decisions pending.")
    for r in sorted(pending_recs, key=lambda r: SEV_ORDER.get(r["severity"], 4)):
        left, right = st.columns([9, 2])
        left.markdown(
            f"{severity_badge(r['severity'])} `{r['category']}` ({r['effort']}) {r['description'][:150]}  \n"
            f"_from: {r['change_title'][:80]}_"
        )
        if right.button("Open →", key=f"rec_{r['id']}", width="stretch"):
            open_change(r["change_id"])

# ---- Throughput ----------------------------------------------------------------
with st.expander("📊 Throughput & status mix"):
    done_n = len([t for t in completed if t["status"] == "done"])
    waived_n = len([t for t in completed if t["status"] == "waived"])
    st.markdown(
        f"**Completed to date:** {done_n} done · {waived_n} waived · "
        f"{len(open_tasks)} still open."
    )
    if tasks:
        status_counts = pd.Series([status_label(t["status"]) for t in tasks]).value_counts()
        st.bar_chart(status_counts)
    else:
        st.caption("No tasks in scope yet.")
