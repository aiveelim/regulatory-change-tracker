"""Regulatory Change Tracker - Inbox (entry point)."""

import streamlit as st

st.set_page_config(page_title="Regulatory Change Tracker", page_icon="📡", layout="wide")

from src import db, matching  # noqa: E402
from src.app_common import (  # noqa: E402
    bootstrap,
    open_change,
    severity_badge,
    sidebar,
    status_label,
)
from src.ingestion import add_change  # noqa: E402

bootstrap()
actor = sidebar()

st.title("📡 Regulatory change inbox")
st.caption(
    "New and in-flight UK FCA regulatory changes, scored by the Tier 1 semantic matcher. "
    "Open a change to assess impact, align departments and track remediation."
)

col_filter, col_add = st.columns([3, 1])
with col_filter:
    show_statuses = st.multiselect(
        "Status filter",
        ["new", "triaged", "assessing", "aligning", "remediating", "compliant", "dismissed"],
        default=["new", "triaged", "assessing", "aligning", "remediating"],
    )


@st.dialog("Add regulatory change manually")
def add_change_dialog():
    title = st.text_input("Title")
    summary = st.text_area("Summary")
    raw = st.text_area("Full text (paste the publication)", height=200)
    url = st.text_input("Source URL", value="https://www.fca.org.uk/")
    if st.button("Add change", type="primary", disabled=not title):
        cid = add_change(
            title=title,
            summary=summary,
            raw_text=raw or summary,
            source_name="Manual entry",
            source_url=url,
            published_at=db.now(),
            actor=actor,
        )
        if cid:
            matching.score_change(cid)
            st.session_state["selected_change"] = cid
            st.rerun()
        else:
            st.warning("Duplicate: an identical change already exists.")


with col_add:
    st.write("")
    if st.button("➕ Add change manually", use_container_width=True):
        add_change_dialog()

changes = db.q(
    """
    SELECT ch.*,
        (SELECT max(combined_score) FROM assessment_controls ac WHERE ac.change_id = ch.id) AS top_score,
        (SELECT count(*) FROM gaps g WHERE g.change_id = ch.id AND g.status = 'open') AS open_gaps,
        (SELECT count(*) FROM tasks t WHERE t.change_id = ch.id AND t.status NOT IN ('done','waived')) AS open_tasks
    FROM changes ch
    ORDER BY ch.created_at DESC
    """
)
changes = [c for c in changes if c["status"] in show_statuses]

if not changes:
    st.info("No changes match the current filter. Poll sources from the Sources page or add one manually.")

for ch in changes:
    with st.container(border=True):
        left, mid, right = st.columns([6, 3, 2])
        with left:
            st.markdown(f"**{ch['title']}**")
            st.caption(
                f"{ch['source_name'] or 'Unknown source'} · published "
                f"{ch['published_at']:%d %b %Y}" if ch["published_at"] else ch["source_name"] or ""
            )
        with mid:
            st.markdown(f"{status_label(ch['status'])} · {severity_badge(ch['priority'])}")
            score = f"{ch['top_score']:.2f}" if ch["top_score"] is not None else "-"
            st.caption(f"Tier 1 top score: {score} · open gaps: {ch['open_gaps']} · open tasks: {ch['open_tasks']}")
        with right:
            if st.button("Open →", key=f"open_{ch['id']}", use_container_width=True):
                open_change(ch["id"])
