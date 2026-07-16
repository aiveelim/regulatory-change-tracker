"""Sources: configured regulatory feeds/pages (FCA, CFTC, NFA, LME, CME, ICE), poll status, manual poll."""

import streamlit as st

from src import access, db, ingestion, matching
from src.app_common import bootstrap, sidebar, throttled_poll

bootstrap()
actor = sidebar()
can_manage = access.can(actor, "manage_sources")

st.title("📶 Regulatory feeds")
st.caption(
    "Configured regulator and exchange sources: UK FCA, US CFTC/NFA, and LME/CME/ICE "
    "rule filings and disciplinary notices. Sources auto-poll when this page is visited "
    "(throttled to once per 30 minutes); use Poll now to force a fetch. Bundled fixture "
    "items keep the demo working offline and are pre-advanced across every lifecycle stage."
)

if can_manage:
    col1, col2 = st.columns([1, 1])
    if col1.button("🔄 Poll sources now", type="primary"):
        with st.spinner("Polling regulatory sources..."):
            results = ingestion.poll_all()
        new_total = sum(r["new"] for r in results)
        for r in results:
            st.write(f"- **{r['name']}**: {r['new']} new item(s), status `{r['status']}`")
        if new_total:
            with st.spinner("Scoring new items with Tier 1..."):
                for change in db.q("SELECT id FROM changes WHERE priority IS NULL"):
                    matching.score_change(change["id"])
        st.success(f"Done - {new_total} new item(s).")

    if col2.button("📦 Reload demo fixture items"):
        added = ingestion.load_demo_fixtures(actor)
        for change in db.q("SELECT id FROM changes WHERE priority IS NULL"):
            matching.score_change(change["id"])
        st.success(f"{added} fixture item(s) loaded (duplicates skipped).")

# Throttled auto-poll on page load (cached for 30 minutes).
auto = throttled_poll()
st.caption("Last auto-poll results: " + ", ".join(f"{r['name']}: {r['status']}" for r in auto))

st.subheader("Configured sources")
sources = db.q("SELECT * FROM sources ORDER BY jurisdiction, name")
st.dataframe(
    [
        {
            "Source": s["name"],
            "Jurisdiction": s["jurisdiction"] or "-",
            "Category": s["category"] or "-",
            "Type": s["source_type"],
            "URL": s["url"],
            "Last checked": s["last_checked"],
            "Last status": s["last_status"] or "-",
        }
        for s in sources
    ],
    width="stretch",
    hide_index=True,
)

st.subheader("Database")
st.caption("The DuckDB file is ephemeral on Streamlit Cloud and re-seeds automatically on cold start.")


@st.dialog("Reset database?")
def reset_dialog():
    st.warning(
        "This permanently deletes every change, assessment, gap, task, notification and "
        "the full audit history, then re-seeds from fixtures."
    )
    if st.button("Yes, reset everything", type="primary"):
        db.reset()
        st.cache_resource.clear()
        st.cache_data.clear()
        st.rerun()


if can_manage and st.button("♻️ Reset database (re-seed from fixtures)"):
    reset_dialog()
