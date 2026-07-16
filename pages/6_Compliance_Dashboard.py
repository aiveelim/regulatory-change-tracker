"""Compliance dashboard: layered views from CCO down to compliance team manager."""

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

st.title("📊 Compliance dashboard")

LENSES = [
    "Chief Compliance Officer",
    "Global Head of Compliance",
    "Head of Compliance",
    "Compliance Team Manager",
]
lens = st.radio("View as", LENSES, horizontal=True, key="dash_lens")
st.caption(
    {
        "Chief Compliance Officer": "Firm-wide regulatory posture: exposure, readiness, where the risk is concentrating - and the ROI of running this capability.",
        "Global Head of Compliance": "Cross-department view: which business areas carry the load, how remediation is trending, and the cost-efficiency of the automation.",
        "Head of Compliance": "The pipeline: what is stuck, what needs a decision, and what is coming up against a deadline.",
        "Compliance Team Manager": "The working queue: tasks, owners and the recommendations awaiting review today.",
    }[lens]
)

# ---- Shared data ---------------------------------------------------------------
SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}

# ROI / cost-of-capability assumptions, surfaced to the senior lenses. Deliberately
# conservative and clearly labelled as illustrative estimates in the UI: the point
# is the order-of-magnitude ROI story a CCO would take to the board, not a precise
# finance figure. Analyst effort is what the tracker removes; AI spend is what it
# costs to run.
ANALYST_HOURLY_COST = 95           # GBP, fully-loaded compliance analyst
MANUAL_TRIAGE_MINUTES = 30         # to read + judge relevance of one item by hand
MANUAL_ASSESSMENT_HOURS = 4        # to hand-draft impact: controls, gaps, routing
EST_LLM_COST_PER_1K_TOKENS = 0.01  # GBP, blended prompt+completion estimate

changes = db.q("SELECT * FROM changes")
active = [c for c in changes if c["status"] not in ("compliant", "dismissed")]
gaps = db.q(
    """SELECT g.*, ch.title AS change_title, d.name AS department
       FROM gaps g JOIN changes ch ON ch.id = g.change_id
       LEFT JOIN departments d ON d.id = g.department_id"""
)
open_gaps = [g for g in gaps if g["status"] == "open"]
tasks = db.q(
    """SELECT t.*, ch.title AS change_title, d.name AS department
       FROM tasks t JOIN changes ch ON ch.id = t.change_id
       LEFT JOIN departments d ON d.id = t.department_id"""
)
open_tasks = [t for t in tasks if t["status"] not in ("done", "waived")]
proposed_recs = db.q(
    """SELECT r.*, g.severity, g.category, ch.title AS change_title
       FROM recommendations r JOIN gaps g ON g.id = r.gap_id
       JOIN changes ch ON ch.id = r.change_id WHERE r.status = 'proposed'"""
)
deadlines = db.q(
    """SELECT rc.*, ch.title AS change_title, ch.id AS cid, g.severity
       FROM required_changes rc JOIN changes ch ON ch.id = rc.change_id
       JOIN gaps g ON g.id = rc.gap_id
       WHERE rc.deadline IS NOT NULL AND rc.deadline != '' AND g.status = 'open'
       ORDER BY rc.deadline"""
)
overdue = [
    t for t in open_tasks if t["due_date"] and t["due_date"] < date.today()
]


def kpi_row(items: list[tuple[str, str | int, str | None]]) -> None:
    cols = st.columns(len(items))
    for col, (label, value, help_text) in zip(cols, items, strict=True):
        col.metric(label, value, help=help_text)


def change_shortlist(rows: list[dict], key_prefix: str, empty_msg: str) -> None:
    if not rows:
        st.success(empty_msg)
        return
    for c in rows:
        with st.container(border=True):
            left, right = st.columns([8, 2])
            left.markdown(
                f"**{c['title'][:110]}**  \n"
                f"{status_label(c['status'])} · {severity_badge(c['priority'])} · "
                f"open gaps: {c.get('open_gaps', '-')} · open tasks: {c.get('open_tasks', '-')}"
            )
            if right.button("Open →", key=f"{key_prefix}_{c['id']}", use_container_width=True):
                open_change(c["id"])


def severity_bar(rows: list[dict], sev_field: str, group_field: str, title: str) -> None:
    if not rows:
        st.caption(f"No data yet for: {title}")
        return
    df = pd.DataFrame(rows)
    df[group_field] = df[group_field].fillna("unrouted")
    pivot = df.pivot_table(index=group_field, columns=sev_field, aggfunc="size", fill_value=0)
    ordered_cols = [s for s in ["critical", "high", "medium", "low"] if s in pivot.columns]
    palette = {"critical": "#d62728", "high": "#ff7f0e", "medium": "#ffdd57", "low": "#2ca02c"}
    st.markdown(f"**{title}**")
    st.bar_chart(pivot[ordered_cols], color=[palette[s] for s in ordered_cols])


def roi_summary() -> dict:
    """Cost-vs-value of the automation, from live spend and assessment counts.

    Value = compliance-analyst effort the tracker removes (free Tier 1 triage of
    every change + AI-drafted impact assessments). Cost = metered AI spend. All
    monetary figures are illustrative estimates from the assumptions above.
    """
    total_changes = len(changes)
    assessed = db.q(
        "SELECT count(DISTINCT change_id) AS n FROM assessments WHERE tier IN ('tier2','fixture')"
    )[0]["n"]
    usage = db.q(
        "SELECT coalesce(sum(prompt_tokens + completion_tokens), 0) AS tokens, count(*) AS calls FROM ai_usage"
    )[0]
    tokens = usage["tokens"]

    triage_hours = total_changes * MANUAL_TRIAGE_MINUTES / 60
    assessment_hours = assessed * MANUAL_ASSESSMENT_HOURS
    hours_saved = triage_hours + assessment_hours
    analyst_value = hours_saved * ANALYST_HOURLY_COST
    ai_spend = tokens / 1000 * EST_LLM_COST_PER_1K_TOKENS
    net_value = analyst_value - ai_spend
    roi_multiple = analyst_value / ai_spend if ai_spend > 0 else None
    auto_share = round(100 * (total_changes - assessed) / total_changes) if total_changes else 0

    return {
        "total_changes": total_changes,
        "assessed": assessed,
        "tokens": tokens,
        "llm_calls": usage["calls"],
        "hours_saved": hours_saved,
        "analyst_value": analyst_value,
        "ai_spend": ai_spend,
        "net_value": net_value,
        "roi_multiple": roi_multiple,
        "roi_label": f"{roi_multiple:,.0f}×" if roi_multiple else "no AI spend yet",
        "auto_share": auto_share,
    }


# Per-change rollup used by several lenses.
rollup = db.q(
    """
    SELECT ch.*,
        (SELECT count(*) FROM gaps g WHERE g.change_id = ch.id AND g.status = 'open') AS open_gaps,
        (SELECT count(*) FROM tasks t WHERE t.change_id = ch.id AND t.status NOT IN ('done','waived')) AS open_tasks,
        (SELECT count(*) FROM recommendations r WHERE r.change_id = ch.id AND r.status = 'proposed') AS proposed_recs
    FROM changes ch
    """
)
active_rollup = sorted(
    (c for c in rollup if c["status"] not in ("compliant", "dismissed")),
    key=lambda c: (SEV_ORDER.get(c["priority"], 4), c["title"]),
)

# ---- Chief Compliance Officer ---------------------------------------------------
if lens == "Chief Compliance Officer":
    total_non_dismissed = [c for c in changes if c["status"] != "dismissed"]
    compliant = [c for c in changes if c["status"] == "compliant"]
    readiness = round(100 * len(compliant) / len(total_non_dismissed)) if total_non_dismissed else 100
    high_critical = [c for c in active if c["priority"] in ("high", "critical")]
    kpi_row([
        ("Active regulatory changes", len(active), "Everything not yet compliant or dismissed"),
        ("High / critical", len(high_critical), "Active changes rated high or critical"),
        ("Open gaps", len(open_gaps), "Compliance gaps not yet remediated"),
        ("Overdue tasks", len(overdue), "Remediation tasks past their due date"),
        ("Compliance readiness", f"{readiness}%", "Changes closed out as compliant vs all non-dismissed"),
    ])

    c1, c2 = st.columns(2)
    with c1:
        status_counts = pd.Series([c["status"] for c in changes]).value_counts()
        st.markdown("**Regulatory change pipeline**")
        st.bar_chart(status_counts)
    with c2:
        severity_bar(open_gaps, "severity", "department", "Open gap severity by department")

    st.subheader("Where the risk is concentrating")
    st.caption("Active high/critical changes - the items a board pack would lead with.")
    change_shortlist(
        [c for c in active_rollup if c["priority"] in ("high", "critical")],
        "cco",
        "No active high or critical regulatory changes.",
    )

    if deadlines:
        st.subheader("Regulatory deadlines on the books")
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Deadline": d["deadline"],
                        "What must change": d["target"],
                        "Type": d["change_type"],
                        "Severity": d["severity"],
                        "Reference": d["regulatory_reference"] or "-",
                        "Regulatory change": d["change_title"][:80],
                    }
                    for d in deadlines
                ]
            ),
            use_container_width=True,
            hide_index=True,
        )

    roi = roi_summary()
    st.subheader("Return on investment - automating regulatory change")
    st.caption(
        f"The board question: what does this capability cover, and what does it cost to run? "
        f"Monetary figures are illustrative estimates from stated assumptions "
        f"(analyst £{ANALYST_HOURLY_COST}/hr, {MANUAL_TRIAGE_MINUTES}-min manual triage, "
        f"{MANUAL_ASSESSMENT_HOURS}-hr manual assessment), not billed amounts."
    )
    kpi_row([
        ("Changes auto-triaged", roi["total_changes"],
         "Every ingested change is screened free by the Tier 1 matcher"),
        ("AI impact assessments", roi["assessed"],
         "Drafts (controls, gaps, routing) the team would otherwise write by hand"),
        ("Analyst hours saved", f"{roi['hours_saved']:,.0f}",
         "Estimated manual triage + assessment effort avoided"),
        ("AI spend (est.)", f"£{roi['ai_spend']:,.2f}",
         f"{roi['tokens']:,} tokens over {roi['llm_calls']} metered call(s)"),
        ("Return on spend", roi["roi_label"],
         "Estimated analyst value delivered per £1 of AI spend"),
    ])
    st.markdown(
        f"""
**The job this does for the firm.** {roi['auto_share']}% of ingested changes were
cleared by the free Tier 1 triage without ever calling the paid model - that gating
is what keeps the AI bill negligible while every item is still screened for risk.
The expensive model is reserved for the {roi['assessed']} change(s) worth a full
impact assessment, each of which would otherwise take a compliance analyst around
{MANUAL_ASSESSMENT_HOURS} hours to draft by hand. Net of the estimated
£{roi['ai_spend']:,.2f} of AI spend, the capability has freed an estimated
**£{roi['net_value']:,.0f}** of analyst capacity to redeploy onto judgement and
remediation - while shrinking the risk of a relevant change being missed.
"""
    )

# ---- Global Head of Compliance --------------------------------------------------
elif lens == "Global Head of Compliance":
    departments = db.q("SELECT * FROM departments ORDER BY name")
    kpi_row([
        ("Departments impacted", len({g["department"] for g in open_gaps if g["department"]}),
         "Departments with at least one open gap"),
        ("Open gaps", len(open_gaps), None),
        ("Open remediation tasks", len(open_tasks), None),
        ("Recommendations awaiting review", len(proposed_recs),
         "Gap recommendations not yet accepted or rejected"),
    ])

    c1, c2 = st.columns(2)
    with c1:
        severity_bar(open_gaps, "severity", "department", "Open gaps by department and severity")
    with c2:
        if open_tasks:
            df = pd.DataFrame(open_tasks)
            df["department"] = df["department"].fillna("unassigned")
            st.markdown("**Open tasks by department and status**")
            st.bar_chart(df.pivot_table(index="department", columns="status", aggfunc="size", fill_value=0))
        else:
            st.caption("No open remediation tasks.")

    st.subheader("Department scorecard")
    rows = []
    for d in departments:
        d_gaps = [g for g in open_gaps if g["department"] == d["name"]]
        d_tasks = [t for t in tasks if t["department"] == d["name"]]
        d_open = [t for t in d_tasks if t["status"] not in ("done", "waived")]
        d_overdue = [t for t in d_open if t["due_date"] and t["due_date"] < date.today()]
        if not d_gaps and not d_tasks:
            continue
        rows.append(
            {
                "Department": d["name"],
                "Compliance team": d["compliance_team"],
                "Head": d["head"],
                "Open gaps": len(d_gaps),
                "Worst gap severity": min(
                    (g["severity"] for g in d_gaps), key=lambda s: SEV_ORDER.get(s, 4), default="-"
                ),
                "Open tasks": len(d_open),
                "Overdue": len(d_overdue),
                "Done/waived": len(d_tasks) - len(d_open),
            }
        )
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.success("No department currently carries open gaps or tasks.")

    roi = roi_summary()
    st.subheader("Cost-efficiency of the automation")
    st.caption(
        "The resourcing case for the capability: analyst effort removed versus the cost "
        "of running it (illustrative estimates). Use it to defend headcount redeployment."
    )
    kpi_row([
        ("Analyst hours saved (est.)", f"{roi['hours_saved']:,.0f}",
         "Manual triage + assessment effort the tracker absorbs"),
        ("AI spend (est.)", f"£{roi['ai_spend']:,.2f}",
         f"{roi['tokens']:,} tokens metered to date"),
        ("Net value freed (est.)", f"£{roi['net_value']:,.0f}",
         "Analyst value delivered net of AI spend"),
        ("Return on spend", roi["roi_label"], "Analyst value per £1 of AI spend"),
    ])

# ---- Head of Compliance ----------------------------------------------------------
elif lens == "Head of Compliance":
    stuck_new = [c for c in active_rollup if c["status"] == "new"]
    blocked_gate = [c for c in active_rollup if c["proposed_recs"] > 0]
    kpi_row([
        ("Untriaged changes", len(stuck_new), "Changes still sitting in the inbox as 'new'"),
        ("Blocked at review gate", len(blocked_gate),
         "Changes that cannot move to remediating until recommendations are reviewed"),
        ("Recommendations awaiting review", len(proposed_recs), None),
        ("Overdue tasks", len(overdue), None),
    ])

    st.subheader("Pipeline by change")
    st.caption("Every active change with its blockers. Severity-ordered, worst first.")
    if not active_rollup:
        st.success("Pipeline is clear - no active regulatory changes.")
    for c in active_rollup:
        with st.container(border=True):
            left, mid, right = st.columns([6, 4, 2])
            left.markdown(f"**{c['title'][:100]}**  \n{status_label(c['status'])} · {severity_badge(c['priority'])}")
            blockers = []
            if c["proposed_recs"]:
                blockers.append(f"🔶 {c['proposed_recs']} recommendation(s) to review")
            if c["open_tasks"]:
                blockers.append(f"🛠️ {c['open_tasks']} task(s) open")
            if c["open_gaps"] and not c["open_tasks"] and not c["proposed_recs"]:
                blockers.append(f"🕳️ {c['open_gaps']} gap(s) with no remediation in flight")
            mid.markdown("  \n".join(blockers) or "✅ nothing blocking")
            if right.button("Open →", key=f"hoc_{c['id']}", use_container_width=True):
                open_change(c["id"])

    if deadlines:
        st.subheader("Deadline watch")
        for d in deadlines:
            left, right = st.columns([8, 2])
            left.markdown(
                f"⏰ **{d['deadline']}** · `{d['change_type']}` {d['target']}  \n"
                f"_{d['regulatory_reference'] or ''}_ · from: {d['change_title'][:80]}"
            )
            if right.button("Open →", key=f"dl_{d['id']}", use_container_width=True):
                open_change(d["cid"])

# ---- Compliance Team Manager -----------------------------------------------------
else:
    kpi_row([
        ("Open tasks", len(open_tasks), None),
        ("In progress", len([t for t in open_tasks if t["status"] == "in_progress"]), None),
        ("Blocked", len([t for t in open_tasks if t["status"] == "blocked"]), None),
        ("Overdue", len(overdue), None),
        ("Recs awaiting review", len(proposed_recs), None),
    ])

    st.subheader("Recommendations awaiting review")
    st.caption("Each accept creates a pre-assigned remediation task; each reject needs a reason.")
    if not proposed_recs:
        st.success("Review queue is empty.")
    for r in sorted(proposed_recs, key=lambda r: SEV_ORDER.get(r["severity"], 4)):
        left, right = st.columns([8, 2])
        left.markdown(
            f"{severity_badge(r['severity'])} `{r['category']}` ({r['effort']}) {r['description'][:160]}  \n"
            f"_from: {r['change_title'][:80]}_"
        )
        if right.button("Open →", key=f"mgr_rec_{r['id']}", use_container_width=True):
            open_change(r["change_id"])

    st.subheader("Team task queue")
    if not open_tasks:
        st.success("No open tasks.")
    else:
        f1, f2 = st.columns(2)
        owners = sorted({t["owner"] for t in open_tasks if t["owner"]})
        f_owner = f1.multiselect("Owner", owners)
        f_status = f2.multiselect("Status", ["open", "in_progress", "blocked"])
        visible = [
            t for t in open_tasks
            if (not f_owner or t["owner"] in f_owner) and (not f_status or t["status"] in f_status)
        ]
        for t in sorted(visible, key=lambda t: (t["due_date"] or date.max, t["created_at"])):
            with st.container(border=True):
                left, mid, right = st.columns([6, 4, 2])
                due = f" · due {t['due_date']}" if t["due_date"] else ""
                overdue_mark = " 🔴 overdue" if t["due_date"] and t["due_date"] < date.today() else ""
                left.markdown(f"**{t['title']}**  \n👤 {t['owner']} · {t['department'] or '-'}{due}{overdue_mark}")
                mid.markdown(f"status: `{t['status']}`  \n_{t['change_title'][:70]}_")
                if right.button("Open →", key=f"mgr_task_{t['id']}", use_container_width=True):
                    open_change(t["change_id"])

        st.markdown("**Workload by owner**")
        df = pd.DataFrame(open_tasks)
        st.bar_chart(df.pivot_table(index="owner", columns="status", aggfunc="size", fill_value=0))
