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
active = [c for c in changes if c["status"] not in ("closed", "not_applicable")]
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
            if right.button("Open →", key=f"{key_prefix}_{c['id']}", width="stretch"):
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


def verdict(level: str, headline: str, subtext: str = "") -> None:
    """Lead every lens with the one-line takeaway (the 'so what'), colour-coded."""
    icon = {"good": "🟢", "warn": "🟠", "bad": "🔴"}[level]
    box = {"good": st.success, "warn": st.warning, "bad": st.error}[level]
    body = f"**{icon} {headline}**"
    if subtext:
        body += "  \n" + subtext
    box(body)


def action_panel(actions: list[dict], empty: str) -> None:
    """Prioritised next-best-actions with jump buttons/links - the explanatory core.

    Each action: {"text": str} plus optionally either
    {"change_id", "key", "btn"} to open a change, or {"page": (path, label, icon)}.
    """
    with st.container(border=True):
        st.markdown("**✅ Do next — in priority order**")
        if not actions:
            st.caption(empty)
            return
        for i, a in enumerate(actions, start=1):
            left, right = st.columns([8, 3])
            left.markdown(f"**{i}.** {a['text']}")
            if a.get("change_id"):
                if right.button(a.get("btn", "Open →"), key=a["key"], width="stretch"):
                    open_change(a["change_id"])
            elif a.get("page"):
                path, label, icon = a["page"]
                # Navigate via st.switch_page rather than st.page_link: page_link
                # reads page_data["url_pathname"], which is absent from the page
                # registry in some hosted page-management modes (pages/ dir +
                # st.navigation) and raises KeyError, taking the whole lens down.
                # switch_page resolves by script path and is robust there.
                if right.button(label, key=f"action_page_{i}", icon=icon, width="stretch"):
                    st.switch_page(path)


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
    (c for c in rollup if c["status"] not in ("closed", "not_applicable")),
    key=lambda c: (SEV_ORDER.get(c["priority"], 4), c["title"]),
)

# ---- Chief Compliance Officer ---------------------------------------------------
if lens == "Chief Compliance Officer":
    applicable = [c for c in changes if c["status"] != "not_applicable"]
    closed_changes = [c for c in changes if c["status"] == "closed"]
    readiness = round(100 * len(closed_changes) / len(applicable)) if applicable else 100
    critical_active = [c for c in active if c["priority"] == "critical"]
    high_critical = [c for c in active if c["priority"] in ("high", "critical")]
    top_risks = [c for c in active_rollup if c["priority"] in ("high", "critical")]

    # 1. The verdict - lead with the posture, not the data.
    if critical_active or overdue:
        bits = []
        if critical_active:
            bits.append(f"{len(critical_active)} critical change(s) active")
        if overdue:
            bits.append(f"{len(overdue)} remediation task(s) overdue")
        verdict("bad", "Regulatory posture needs senior action.",
                " · ".join(bits) + f" · compliance readiness {readiness}%.")
    elif high_critical:
        verdict("warn", f"{len(high_critical)} high-priority change(s) need senior focus.",
                f"No criticals and nothing overdue, but keep these moving. Readiness {readiness}%.")
    else:
        verdict("good", "The firm is on top of regulatory change.",
                f"{len(active)} active change(s), none high or critical, nothing overdue. Readiness {readiness}%.")

    # 2. What to do about it.
    actions: list[dict] = []
    for c in top_risks[:3]:
        actions.append({
            "text": f"Steer the response to **{c['title'][:80]}** "
                    f"({severity_badge(c['priority'])} · {c['open_gaps']} open gap(s) · {c['open_tasks']} open task(s)).",
            "change_id": c["id"], "key": f"cco_act_{c['id']}",
        })
    if overdue:
        actions.append({
            "text": f"Direct the Head of Compliance to clear **{len(overdue)} overdue task(s)** before the next board update.",
            "page": ("pages/4_Remediation_Board.py", "Remediation board", "🛠️"),
        })
    if deadlines:
        actions.append({
            "text": f"Confirm remediation is scheduled against **{len(deadlines)} regulatory deadline(s)** on the books.",
        })
    action_panel(actions, empty="No high/critical exposure and nothing overdue - hold course and monitor.")

    # 3. The numbers behind the verdict.
    st.markdown("#### Posture at a glance")
    kpi_row([
        ("Active regulatory changes", len(active), "Everything not yet closed or marked not applicable"),
        ("High / critical", len(high_critical), "Active changes rated high or critical"),
        ("Open gaps", len(open_gaps), "Compliance gaps not yet remediated"),
        ("Overdue tasks", len(overdue), "Remediation tasks past their due date"),
        ("Compliance readiness", f"{readiness}%", "Changes closed vs all applicable changes"),
    ])

    st.markdown("#### Where the risk is concentrating")
    st.caption("Every active high/critical change - the full shortlist a board pack would lead with.")
    change_shortlist(top_risks, "cco", "No active high or critical regulatory changes.")

    if deadlines:
        st.markdown("#### Regulatory deadlines on the books")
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
            width="stretch",
            hide_index=True,
        )

    # 4. The ROI story (cost side of the CCO's job).
    roi = roi_summary()
    st.markdown("#### Return on investment - automating regulatory change")
    st.caption(
        f"What the capability covers versus what it costs to run. Monetary figures are illustrative "
        f"estimates from stated assumptions (analyst £{ANALYST_HOURLY_COST}/hr, {MANUAL_TRIAGE_MINUTES}-min "
        f"manual triage, {MANUAL_ASSESSMENT_HOURS}-hr manual assessment), not billed amounts."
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

    with st.expander("📈 Explore the underlying data"):
        c1, c2 = st.columns(2)
        with c1:
            status_counts = pd.Series([status_label(c["status"]) for c in changes]).value_counts()
            st.markdown("**Regulatory change pipeline**")
            st.bar_chart(status_counts)
        with c2:
            severity_bar(open_gaps, "severity", "department", "Open gap severity by department")

# ---- Global Head of Compliance --------------------------------------------------
elif lens == "Global Head of Compliance":
    departments = db.q("SELECT * FROM departments ORDER BY name")

    # Build the scorecard first so the headline can name the pressure point.
    score_rows = []
    for d in departments:
        d_gaps = [g for g in open_gaps if g["department"] == d["name"]]
        d_tasks = [t for t in tasks if t["department"] == d["name"]]
        d_open = [t for t in d_tasks if t["status"] not in ("done", "waived")]
        d_overdue = [t for t in d_open if t["due_date"] and t["due_date"] < date.today()]
        if not d_gaps and not d_tasks:
            continue
        worst = min(
            (g["severity"] for g in d_gaps), key=lambda s: SEV_ORDER.get(s, 4), default="-"
        )
        score_rows.append({
            "Department": d["name"], "Compliance team": d["compliance_team"], "Head": d["head"],
            "Open gaps": len(d_gaps), "Worst gap severity": worst,
            "Open tasks": len(d_open), "Overdue": len(d_overdue),
            "Done/waived": len(d_tasks) - len(d_open),
            "_sev": SEV_ORDER.get(worst, 4), "_overdue": len(d_overdue),
        })
    ranked = sorted(score_rows, key=lambda r: (r["_sev"], -r["_overdue"], -r["Open gaps"]))

    # 1. The verdict - name the business area under most pressure.
    if not ranked:
        verdict("good", "No business area is carrying open regulatory work.",
                "Nothing to reallocate right now.")
    else:
        pp = ranked[0]
        any_overdue = any(r["_overdue"] for r in ranked)
        level = "bad" if (pp["_sev"] <= 1 or any_overdue) else "warn"
        verdict(level, f"{pp['Department']} is the pressure point.",
                f"{pp['Open gaps']} open gap(s), worst severity {pp['Worst gap severity']}, "
                f"{pp['Overdue']} overdue · {len(ranked)} department(s) carrying load.")

    # 2. What to do about it.
    actions = []
    for r in ranked[:3]:
        if r["Open gaps"] or r["Overdue"]:
            actions.append({
                "text": f"Resource **{r['Department']}** (head: {r['Head']}) - "
                        f"{r['Open gaps']} open gap(s), worst {r['Worst gap severity']}, {r['Overdue']} overdue.",
                "page": ("pages/3_Gap_Register.py", "Gap register", "🔍"),
            })
    if proposed_recs:
        actions.append({
            "text": f"**{len(proposed_recs)} recommendation(s)** await review and are holding up remediation - "
                    "press the Team Manager to clear the queue.",
            "page": ("pages/4_Remediation_Board.py", "Remediation board", "🛠️"),
        })
    action_panel(actions, empty="No department is under pressure - capacity looks balanced.")

    # 3. The numbers behind the verdict.
    st.markdown("#### Load at a glance")
    kpi_row([
        ("Departments impacted", len({g["department"] for g in open_gaps if g["department"]}),
         "Departments with at least one open gap"),
        ("Open gaps", len(open_gaps), None),
        ("Open remediation tasks", len(open_tasks), None),
        ("Recommendations awaiting review", len(proposed_recs),
         "Gap recommendations not yet accepted or rejected"),
    ])

    st.markdown("#### Department scorecard")
    st.caption("Ranked worst-first: the top row is where to add or rebalance capacity.")
    if ranked:
        display = [{k: v for k, v in r.items() if not k.startswith("_")} for r in ranked]
        st.dataframe(pd.DataFrame(display), width="stretch", hide_index=True)
    else:
        st.success("No department currently carries open gaps or tasks.")

    # 4. The cost-efficiency story (resourcing case).
    roi = roi_summary()
    st.markdown("#### Cost-efficiency of the automation")
    st.caption(
        "The resourcing case: analyst effort removed versus the cost of running the capability "
        "(illustrative estimates). Use it to defend redeploying freed capacity to the pressure points above."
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

    with st.expander("📈 Explore the underlying data"):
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

# ---- Head of Compliance ----------------------------------------------------------
elif lens == "Head of Compliance":
    stuck_new = [c for c in active_rollup if c["status"] == "new"]
    blocked_gate = sorted(
        (c for c in active_rollup if c["proposed_recs"] > 0),
        key=lambda c: SEV_ORDER.get(c["priority"], 4),
    )

    # 1. The verdict - lead with the biggest blocker.
    if blocked_gate or overdue:
        bits = []
        if blocked_gate:
            bits.append(f"{len(blocked_gate)} change(s) blocked at the review gate")
        if overdue:
            bits.append(f"{len(overdue)} task(s) overdue")
        verdict("bad", "The pipeline has blockers that need you.", " · ".join(bits) + ".")
    elif stuck_new:
        verdict("warn", f"{len(stuck_new)} change(s) are waiting to be triaged.",
                "Nothing blocked downstream yet - keep the front of the pipeline moving.")
    else:
        verdict("good", "The pipeline is flowing.",
                f"{len(active_rollup)} active change(s), none untriaged or blocked at the gate.")

    # 2. What to do about it - specific changes, in priority order.
    actions = []
    for c in stuck_new[:2]:
        actions.append({
            "text": f"Triage **{c['title'][:80]}** ({severity_badge(c['priority'])}) - still sitting as new.",
            "change_id": c["id"], "key": f"hoc_new_{c['id']}",
        })
    for c in blocked_gate[:3]:
        actions.append({
            "text": f"Review **{c['proposed_recs']} recommendation(s)** on **{c['title'][:65]}** to unblock remediation.",
            "change_id": c["id"], "key": f"hoc_gate_{c['id']}",
        })
    if overdue:
        actions.append({
            "text": f"Escalate **{len(overdue)} overdue task(s)** with the owning departments.",
            "page": ("pages/4_Remediation_Board.py", "Remediation board", "🛠️"),
        })
    if stuck_new:
        actions.append({
            "text": "Work the full triage queue front-to-back.",
            "page": ("pages/0_Inbox.py", "Triage inbox", "📥"),
        })
    action_panel(actions, empty="Nothing stuck and nothing overdue - the pipeline is healthy.")

    # 3. The numbers behind the verdict.
    st.markdown("#### Pipeline health at a glance")
    kpi_row([
        ("Untriaged changes", len(stuck_new), "Changes still sitting in the inbox as 'new'"),
        ("Blocked at review gate", len(blocked_gate),
         "Changes that cannot move to In Progress until recommendations are reviewed"),
        ("Recommendations awaiting review", len(proposed_recs), None),
        ("Overdue tasks", len(overdue), None),
    ])

    st.markdown("#### Pipeline by change")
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
            if right.button("Open →", key=f"hoc_{c['id']}", width="stretch"):
                open_change(c["id"])

    if deadlines:
        st.markdown("#### Deadline watch")
        for d in deadlines:
            left, right = st.columns([8, 2])
            left.markdown(
                f"⏰ **{d['deadline']}** · `{d['change_type']}` {d['target']}  \n"
                f"_{d['regulatory_reference'] or ''}_ · from: {d['change_title'][:80]}"
            )
            if right.button("Open →", key=f"dl_{d['id']}", width="stretch"):
                open_change(d["cid"])

# ---- Compliance Team Manager -----------------------------------------------------
else:
    blocked_tasks = [t for t in open_tasks if t["status"] == "blocked"]
    in_progress = [t for t in open_tasks if t["status"] == "in_progress"]
    recs_sorted = sorted(proposed_recs, key=lambda r: SEV_ORDER.get(r["severity"], 4))

    # 1. The verdict - today's working picture.
    if overdue or blocked_tasks:
        bits = []
        if overdue:
            bits.append(f"{len(overdue)} overdue")
        if blocked_tasks:
            bits.append(f"{len(blocked_tasks)} blocked")
        verdict("bad", "The team has work that is stuck.",
                " · ".join(bits) + f" · {len(proposed_recs)} recommendation(s) to review.")
    elif proposed_recs:
        verdict("warn", f"{len(proposed_recs)} recommendation(s) are waiting for review.",
                "No overdue or blocked tasks - clear the queue to keep work flowing to the team.")
    else:
        verdict("good", "The team's queue is under control.",
                f"{len(open_tasks)} open task(s), none blocked or overdue, and the review queue is clear.")

    # 2. What to do about it.
    actions = []
    if recs_sorted:
        top = recs_sorted[0]
        actions.append({
            "text": f"Review the top recommendation: {severity_badge(top['severity'])} `{top['category']}` "
                    f"{top['description'][:90]} (from {top['change_title'][:50]}).",
            "change_id": top["change_id"], "key": f"mgr_top_rec_{top['id']}",
        })
    for t in blocked_tasks[:2]:
        actions.append({
            "text": f"Unblock **{t['title'][:70]}** (owner: {t['owner']}).",
            "change_id": t["change_id"], "key": f"mgr_blk_{t['id']}",
        })
    if overdue:
        actions.append({
            "text": f"Chase **{len(overdue)} overdue task(s)** with their owners.",
            "page": ("pages/4_Remediation_Board.py", "Remediation board", "🛠️"),
        })
    action_panel(actions, empty="Review queue is clear and nothing is blocked or overdue - steady state.")

    # 3. The numbers behind the verdict.
    st.markdown("#### Team workload at a glance")
    kpi_row([
        ("Open tasks", len(open_tasks), None),
        ("In progress", len(in_progress), None),
        ("Blocked", len(blocked_tasks), None),
        ("Overdue", len(overdue), None),
        ("Recs awaiting review", len(proposed_recs), None),
    ])

    st.markdown("#### Recommendations awaiting review")
    st.caption("Severity-ordered. Each accept creates a pre-assigned remediation task; each reject needs a reason.")
    if not proposed_recs:
        st.success("Review queue is empty.")
    for r in recs_sorted:
        left, right = st.columns([8, 2])
        left.markdown(
            f"{severity_badge(r['severity'])} `{r['category']}` ({r['effort']}) {r['description'][:160]}  \n"
            f"_from: {r['change_title'][:80]}_"
        )
        if right.button("Open →", key=f"mgr_rec_{r['id']}", width="stretch"):
            open_change(r["change_id"])

    st.markdown("#### Team task queue")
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
                if right.button("Open →", key=f"mgr_task_{t['id']}", width="stretch"):
                    open_change(t["change_id"])

        with st.expander("📈 Workload by owner"):
            df = pd.DataFrame(open_tasks)
            st.bar_chart(df.pivot_table(index="owner", columns="status", aggfunc="size", fill_value=0))
