"""Shared Streamlit helpers: bootstrap, caching, sidebar chrome."""

from __future__ import annotations

import streamlit as st

from . import access, db, ingestion, matching

SEVERITY_COLORS = {"low": "🟢", "medium": "🟡", "high": "🟠", "critical": "🔴", None: "⚪"}
STATUS_LABELS = {
    "new": "🆕 New",
    "relevant": "📋 Relevant",
    "assessing": "🔎 Assessing",
    "reviewing": "🧭 Reviewing",
    "in_progress": "🛠️ In Progress",
    "closed": "✅ Closed",
    "not_applicable": "🚫 Not Applicable",
}


@st.cache_resource(show_spinner="Loading embedding model (Model2Vec potion-base-8M)...")
def get_embedder():
    return matching.get_model()


@st.cache_resource(show_spinner="Preparing database and seed data...")
def bootstrap() -> bool:
    """Create schema, seed fixtures and demo changes, run Tier 1 on them."""
    get_embedder()
    db.get_conn()
    if not db.is_seeded():
        db.seed(matching.embed)
    added = ingestion.load_demo_fixtures()
    if added:
        for change in db.q("SELECT id FROM changes WHERE priority IS NULL"):
            matching.score_change(change["id"])
    return True


@st.cache_data(ttl=1800, show_spinner=False)
def throttled_poll() -> list[dict]:
    """Auto-poll live FCA sources at most every 30 minutes per process."""
    return ingestion.poll_all()


def sidebar() -> str:
    """Common sidebar chrome: notifications and AI usage, scoped by persona.

    The persona is chosen in streamlit_app.py (access.persona_selector) before
    navigation is built; this only reads it back and returns the actor name.
    Compliance notifications and AI usage are hidden from personas whose Data
    Access Policy does not include compliance content (e.g. the IT Owner).
    """
    role = access.current_role()

    if not access.can(role, "view_notifications"):
        return role

    unread = db.q("SELECT count(*) AS n FROM notifications WHERE NOT read")[0]["n"]
    with st.sidebar.expander(f"🔔 Notifications ({unread} unread)"):
        notes = db.q("SELECT * FROM notifications ORDER BY ts DESC LIMIT 10")
        if not notes:
            st.caption("No notifications yet.")
        for n in notes:
            marker = "🟦" if not n["read"] else "▫️"
            st.markdown(f"{marker} **{n['department']}** ({n['compliance_team']})  \n{n['message']}")
        if notes and st.button("Mark all read", key="mark_read"):
            db.x("UPDATE notifications SET read = TRUE", [])
            st.rerun()

    usage = db.q(
        "SELECT count(*) AS calls, coalesce(sum(prompt_tokens + completion_tokens),0) AS tokens FROM ai_usage"
    )[0]
    st.sidebar.caption(f"LLM usage: {usage['calls']} call(s), {usage['tokens']} tokens")
    return role


def severity_badge(sev: str | None) -> str:
    return f"{SEVERITY_COLORS.get(sev, '⚪')} {sev or 'unscored'}"


def status_label(status: str) -> str:
    return STATUS_LABELS.get(status, status)


def open_change(change_id: str) -> None:
    st.session_state["selected_change"] = change_id
    st.switch_page("pages/1_Change_Detail.py")
