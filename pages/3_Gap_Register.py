"""Gap register: all gaps across changes with filters."""

import streamlit as st

st.set_page_config(page_title="Gap register", page_icon="🕳️", layout="wide")

from src import db  # noqa: E402
from src.app_common import bootstrap, open_change, severity_badge, sidebar  # noqa: E402

bootstrap()
actor = sidebar()

st.title("🕳️ Gap register")
st.caption("Every identified gap across all regulatory changes, with recommendation status.")

gaps = db.q(
    """
    SELECT g.*, ch.title AS change_title, d.name AS department,
           r.description AS recommendation, r.effort, r.status AS rec_status,
           (SELECT count(*) FROM required_changes rc WHERE rc.gap_id = g.id) AS required_change_count
    FROM gaps g
    JOIN changes ch ON ch.id = g.change_id
    LEFT JOIN departments d ON d.id = g.department_id
    LEFT JOIN recommendations r ON r.gap_id = g.id
    ORDER BY CASE g.severity WHEN 'critical' THEN 0 WHEN 'high' THEN 1
             WHEN 'medium' THEN 2 ELSE 3 END, ch.title
    """
)

c1, c2, c3, c4 = st.columns(4)
dep_names = sorted({g["department"] for g in gaps if g["department"]})
f_dep = c1.multiselect("Department", dep_names)
f_cat = c2.multiselect("Category", ["process", "workflow", "tooling", "control"])
f_sev = c3.multiselect("Severity", ["low", "medium", "high", "critical"])
f_rec = c4.multiselect("Recommendation status", ["proposed", "converted", "rejected"])

filtered = [
    g for g in gaps
    if (not f_dep or g["department"] in f_dep)
    and (not f_cat or g["category"] in f_cat)
    and (not f_sev or g["severity"] in f_sev)
    and (not f_rec or g["rec_status"] in f_rec)
]

open_count = len({g["id"] for g in filtered if g["status"] == "open"})
st.metric("Open gaps (filtered)", open_count)

if not filtered:
    st.info("No gaps match the current filters. Run Tier 2 assessments to generate gap analyses.")

for g in filtered:
    with st.container(border=True):
        left, right = st.columns([8, 2])
        with left:
            st.markdown(
                f"`{g['category']}` · {severity_badge(g['severity'])} · "
                f"**{g['department'] or 'unrouted'}** · {'🔓 open' if g['status'] == 'open' else '🔒 closed'}"
            )
            st.markdown(f"**{g['description'] or g['requirement']}**")
            st.caption(f"From: {g['change_title']}")
            if g["required_change_count"]:
                with st.expander(f"🔧 {g['required_change_count']} change(s) required by this update"):
                    for rc in db.q(
                        "SELECT * FROM required_changes WHERE gap_id = ? ORDER BY change_type", [g["id"]]
                    ):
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
            if g["recommendation"]:
                st.markdown(f"💡 ({g['effort']}, {g['rec_status']}) {g['recommendation']}")
        with right:
            if st.button("Open change →", key=f"g_{g['id']}_{g['rec_status']}", use_container_width=True):
                open_change(g["change_id"])
