"""Internal Auditor: independent, read-only assurance over the compliance process.

Third-line lens. The internal auditor does not run the process; they test whether it
is operating as designed and evidenced. This page gives them what an audit needs:
a scoped population, an independent random sample to vouch end-to-end, automated
exception testing over the whole population (completeness, evidence, segregation),
and a filterable audit trail. Strictly read-only - nothing here mutates a record.
"""

import random

import pandas as pd
import streamlit as st

from src import db
from src.app_common import (
    bootstrap,
    open_change,
    sidebar,
    status_label,
)

bootstrap()
actor = sidebar()

st.title("🔍 Internal audit")
st.caption(
    "Independent assurance over regulatory change management: sample-based testing, "
    "automated exception checks across the full population, and the complete audit trail. "
    "This view is read-only - it observes the control environment, it does not operate it."
)

# ---- Population ----------------------------------------------------------------
changes = db.q("SELECT * FROM changes ORDER BY created_at")
assessments = db.q("SELECT * FROM assessments")
gaps = db.q("SELECT * FROM gaps")
tasks = db.q("SELECT * FROM tasks")
recommendations = db.q("SELECT * FROM recommendations")
audit_events = db.q("SELECT * FROM audit_events ORDER BY ts DESC")

assessed_change_ids = {a["change_id"] for a in assessments}
tasks_by_change: dict[str, list[dict]] = {}
for t in tasks:
    tasks_by_change.setdefault(t["change_id"], []).append(t)
recs_by_change: dict[str, list[dict]] = {}
for r in recommendations:
    recs_by_change.setdefault(r["change_id"], []).append(r)
gaps_by_change: dict[str, list[dict]] = {}
for g in gaps:
    gaps_by_change.setdefault(g["change_id"], []).append(g)
events_by_change: dict[str, int] = {}
for e in audit_events:
    events_by_change[e["entity_id"]] = events_by_change.get(e["entity_id"], 0) + 1

# ---- Exception testing over the whole population -------------------------------
# Each finding is a control-operation exception an auditor would raise. Kept as a
# list of (severity, title, rows, explain) so we can both headline and drill in.
BEYOND_NEW = {"triaged", "assessing", "aligning", "remediating", "compliant"}

unassessed = [
    c for c in changes
    if c["status"] in BEYOND_NEW and c["id"] not in assessed_change_ids
]
open_gaps_no_remediation = [
    g for g in gaps
    if g["status"] == "open"
    and not any(t["gap_id"] == g["id"] for t in tasks)
    and not any(r["gap_id"] == g["id"] and r["status"] in ("proposed", "converted") for r in recommendations)
]
done_no_evidence = [t for t in tasks if t["status"] == "done" and not (t["evidence"] or "").strip()]
waived_no_reason = [t for t in tasks if t["status"] == "waived" and not (t["waive_reason"] or "").strip()]
rejected_no_reason = [
    r for r in recommendations if r["status"] == "rejected" and not (r["reject_reason"] or "").strip()
]
# Reliance on AI without a human in the loop: Tier 2 / fixture assessments never edited.
ai_unreviewed = [a for a in assessments if a["tier"] in ("tier2", "fixture") and not a["human_edited"]]
# Gating integrity: a change should never be 'compliant' with open gaps/tasks.
compliant_with_open = [
    c for c in changes
    if c["status"] == "compliant"
    and (
        any(g["status"] == "open" for g in gaps_by_change.get(c["id"], []))
        or any(t["status"] not in ("done", "waived") for t in tasks_by_change.get(c["id"], []))
    )
]

findings = [
    ("high", "Changes progressed without an impact assessment", unassessed,
     "Changes moved beyond 'new' but have no assessment on file - the impact step was skipped or not recorded."),
    ("high", "Change marked compliant with open gaps/tasks", compliant_with_open,
     "Sign-off gating should prevent this; any hit is a control-integrity exception to investigate."),
    ("medium", "Open gaps with no remediation in flight", open_gaps_no_remediation,
     "Gaps left open with neither a recommendation nor a task - remediation completeness gap."),
    ("medium", "Tasks closed 'done' without evidence", done_no_evidence,
     "Remediation signed off with no evidence recorded to support closure."),
    ("medium", "Tasks waived without a reason", waived_no_reason,
     "A waiver removes a control action; it must carry a documented justification."),
    ("low", "Recommendations rejected without a reason", rejected_no_reason,
     "Rejections should record why, for a complete decision trail."),
    ("low", "AI assessments never human-reviewed", ai_unreviewed,
     "Model-generated assessments relied upon without a human edit/confirmation - oversight of AABC."),
]
total_exceptions = sum(len(rows) for _, _, rows, _ in findings)
high_hits = sum(len(rows) for sev, _, rows, _ in findings if sev == "high" and rows)

# ---- Verdict -------------------------------------------------------------------
if high_hits:
    st.error(
        f"**🔴 Control exceptions require attention.** "
        f"{total_exceptions} exception(s) across {len([f for f in findings if f[2]])} category(ies), "
        f"including {high_hits} high-severity. See findings below."
    )
elif total_exceptions:
    st.warning(
        f"**🟠 Minor exceptions noted.** {total_exceptions} exception(s) across "
        f"{len([f for f in findings if f[2]])} category(ies); none high-severity."
    )
else:
    st.success(
        "**🟢 No exceptions detected.** Every tested control operated and is evidenced "
        "across the current population."
    )

# ---- Scope KPIs ----------------------------------------------------------------
st.markdown("#### Audit scope")
cols = st.columns(6)
for col, (label, value, help_text) in zip(
    cols,
    [
        ("Changes in population", len(changes), "All ingested regulatory changes"),
        ("Assessed", len(assessed_change_ids), "Changes with at least one assessment"),
        ("Gaps", len(gaps), "Identified compliance gaps"),
        ("Tasks", len(tasks), "Remediation tasks raised"),
        ("Audit events", len(audit_events), "Immutable actions logged"),
        ("Exceptions", total_exceptions, "Total testing exceptions found"),
    ],
    strict=True,
):
    col.metric(label, value, help=help_text)

# ---- Findings register ---------------------------------------------------------
st.markdown("#### Findings register")
st.caption("Automated exception tests run across the whole population. Expand any finding with hits to drill into the records.")

sev_icon = {"high": "🔴", "medium": "🟠", "low": "🟡"}
summary_rows = []
for sev, title, rows, _explain in findings:
    summary_rows.append({
        "Severity": f"{sev_icon[sev]} {sev}",
        "Finding": title,
        "Exceptions": len(rows),
        "Result": "PASS" if not rows else "EXCEPTION",
    })
st.dataframe(pd.DataFrame(summary_rows), width="stretch", hide_index=True)

for sev, title, rows, explain in findings:
    if not rows:
        continue
    with st.expander(f"{sev_icon[sev]} {title} — {len(rows)} exception(s)"):
        st.caption(explain)
        for row in rows[:50]:
            # Rows can be changes, gaps, tasks or recommendations - resolve a change id to jump to.
            cid = row.get("id") if "title" in row and "status" in row and "change_id" not in row else row.get("change_id")
            label = row.get("title") or row.get("description") or row.get("requirement") or row.get("id")
            left, right = st.columns([9, 2])
            left.markdown(f"- {str(label)[:140]}")
            if cid and right.button("Open →", key=f"find_{title[:6]}_{row['id']}", width="stretch"):
                open_change(cid)
        if len(rows) > 50:
            st.caption(f"… and {len(rows) - 50} more.")

# ---- Sample-based testing ------------------------------------------------------
st.markdown("#### Sample-based testing")
st.caption(
    "Draw an independent random sample of changes and vouch each one end-to-end: was it assessed, "
    "were gaps and remediation raised, is it evidenced, and does the audit trail corroborate it?"
)

if not changes:
    st.info("No changes in the population to sample.")
else:
    c1, c2, _ = st.columns([2, 2, 6])
    max_n = len(changes)
    n = c1.slider("Sample size", 1, max_n, min(5, max_n), key="ia_n")
    if "ia_seed" not in st.session_state:
        st.session_state["ia_seed"] = 1
    if c2.button("🎲 Draw new sample", width="stretch"):
        st.session_state["ia_seed"] += 1

    rng = random.Random(f"{st.session_state['ia_seed']}:{n}")
    sample = rng.sample(changes, n)

    test_rows = []
    for c in sample:
        c_tasks = tasks_by_change.get(c["id"], [])
        c_gaps = gaps_by_change.get(c["id"], [])
        closed = [t for t in c_tasks if t["status"] in ("done", "waived")]
        evidenced = [t for t in closed if (t["evidence"] or t["waive_reason"] or "").strip()]
        assessed = c["id"] in assessed_change_ids
        exceptions = []
        if c["status"] in BEYOND_NEW and not assessed:
            exceptions.append("no assessment")
        if closed and len(evidenced) < len(closed):
            exceptions.append("closure not fully evidenced")
        if c["status"] == "compliant" and (
            any(g["status"] == "open" for g in c_gaps)
            or any(t["status"] not in ("done", "waived") for t in c_tasks)
        ):
            exceptions.append("compliant with open items")
        test_rows.append({
            "Change": c["title"][:70],
            "Status": status_label(c["status"]),
            "Priority": c["priority"] or "-",
            "Assessed": "✅" if assessed else "❌",
            "Gaps": len(c_gaps),
            "Tasks (closed)": f"{len(c_tasks)} ({len(closed)})",
            "Audit events": events_by_change.get(c["id"], 0),
            "Result": "🟢 pass" if not exceptions else "🔴 " + ", ".join(exceptions),
            "_cid": c["id"],
        })
    st.dataframe(
        pd.DataFrame([{k: v for k, v in r.items() if not k.startswith("_")} for r in test_rows]),
        width="stretch",
        hide_index=True,
    )
    st.caption("Open a sampled change to inspect its full working papers.")
    jump = st.columns(min(len(sample), 5))
    for i, r in enumerate(test_rows):
        col = jump[i % len(jump)]
        if col.button(f"Open: {r['Change'][:22]}…", key=f"ia_open_{r['_cid']}", width="stretch"):
            open_change(r["_cid"])

# ---- Audit trail ---------------------------------------------------------------
st.markdown("#### Audit trail")
st.caption("The immutable log of who did what, when. Filter to test segregation of duties and reconstruct decisions.")

if not audit_events:
    st.info("No audit events recorded yet.")
else:
    actors = sorted({e["actor"] for e in audit_events if e["actor"]})
    entity_types = sorted({e["entity_type"] for e in audit_events if e["entity_type"]})
    f1, f2, f3 = st.columns(3)
    f_actor = f1.multiselect("Actor", actors)
    f_entity = f2.multiselect("Entity type", entity_types)
    f_search = f3.text_input("Search action / detail")

    def matches(e: dict) -> bool:
        if f_actor and e["actor"] not in f_actor:
            return False
        if f_entity and e["entity_type"] not in f_entity:
            return False
        if f_search:
            hay = f"{e['action']} {e['detail']}".lower()
            if f_search.lower() not in hay:
                return False
        return True

    visible = [e for e in audit_events if matches(e)]
    st.caption(f"Showing {len(visible)} of {len(audit_events)} event(s).")
    st.dataframe(
        pd.DataFrame([
            {
                "When": e["ts"],
                "Actor": e["actor"],
                "Entity": e["entity_type"],
                "Action": e["action"],
                "Detail": (e["detail"] or "")[:120],
            }
            for e in visible[:500]
        ]),
        width="stretch",
        hide_index=True,
    )

    with st.expander("👥 Segregation of duties — actions by actor"):
        sod = {}
        for e in audit_events:
            sod.setdefault(e["actor"] or "unknown", set()).add(e["action"])
        st.dataframe(
            pd.DataFrame([
                {"Actor": a, "Distinct actions": len(acts), "Actions": ", ".join(sorted(acts))[:200]}
                for a, acts in sorted(sod.items())
            ]),
            width="stretch",
            hide_index=True,
        )
