"""Remediation board: tasks by status, owner and department."""

import streamlit as st

st.set_page_config(page_title="Remediation board", page_icon="🛠️", layout="wide")

from src import db, workflow  # noqa: E402
from src.app_common import bootstrap, open_change, sidebar  # noqa: E402

bootstrap()
actor = sidebar()

st.title("🛠️ Remediation board")
st.caption("Tasks created from accepted recommendations, grouped by status.")

TASKS_SQL = """SELECT t.*, ch.title AS change_title, d.name AS department FROM tasks t
       JOIN changes ch ON ch.id = t.change_id
       LEFT JOIN departments d ON d.id = t.department_id
       ORDER BY t.updated_at DESC"""

tasks = db.q(TASKS_SQL)

owners = sorted({t["owner"] for t in tasks if t["owner"]})
deps = sorted({t["department"] for t in tasks if t["department"]})
c1, c2 = st.columns(2)
f_owner = c1.multiselect("Owner", owners)
f_dep = c2.multiselect("Department", deps)


@st.fragment
def board():
    # Re-query inside the fragment: fragment reruns must see fresh task state,
    # otherwise a move re-renders stale lanes and re-fires the move selector.
    visible = [
        t for t in db.q(TASKS_SQL)
        if (not f_owner or t["owner"] in f_owner) and (not f_dep or t["department"] in f_dep)
    ]
    lanes = ["open", "in_progress", "blocked", "done", "waived"]
    lane_labels = {
        "open": "📥 Open", "in_progress": "🏃 In progress", "blocked": "⛔ Blocked",
        "done": "✅ Done", "waived": "🏳️ Waived",
    }
    cols = st.columns(len(lanes))
    for lane, col in zip(lanes, cols, strict=True):
        lane_tasks = [t for t in visible if t["status"] == lane]
        col.markdown(f"**{lane_labels[lane]} ({len(lane_tasks)})**")
        for t in lane_tasks:
            with col.container(border=True):
                st.markdown(f"**{t['title']}**")
                st.caption(f"👤 {t['owner']} · {t['department'] or '-'}  \n{t['change_title'][:60]}")
                moves = [s for s in workflow.TASK_STATUSES if s != lane and s != "waived"]
                new = st.selectbox(
                    "Move", ["-"] + moves, key=f"mv_{t['id']}", label_visibility="collapsed"
                )
                if new != "-" and new != t["status"]:
                    workflow.set_task_status(t["id"], new, actor)
                    st.rerun(scope="fragment")
                if st.button("Open change", key=f"oc_{t['id']}"):
                    open_change(t["change_id"])
    if not visible:
        st.info("No tasks yet. Accept recommendations on a change's Gaps tab to create tasks.")


board()
