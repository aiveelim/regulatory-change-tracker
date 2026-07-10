"""Controls library: browse/edit sample controls, keyword tags and owners."""

import streamlit as st

st.set_page_config(page_title="Controls library", page_icon="🗂️", layout="wide")

from src import db  # noqa: E402
from src.app_common import bootstrap, sidebar  # noqa: E402

bootstrap()
actor = sidebar()

st.title("🗂️ Controls library")
st.caption("Internal control library mapped to Marex-style business processes and FCA sourcebooks.")

departments = db.q("SELECT * FROM departments ORDER BY function_type, name")
dep_filter = st.multiselect("Department", [d["name"] for d in departments])

controls = db.q(
    """SELECT c.*, d.name AS department, d.compliance_team FROM controls c
       JOIN departments d ON d.id = c.department_id ORDER BY c.code"""
)
if dep_filter:
    controls = [c for c in controls if c["department"] in dep_filter]

st.dataframe(
    [
        {
            "Code": c["code"],
            "Control": c["name"],
            "Department": c["department"],
            "Owner": c["owner"],
            "Sourcebooks": c["sourcebooks"],
            "Compliance team": c["compliance_team"],
        }
        for c in controls
    ],
    use_container_width=True,
    hide_index=True,
)

st.subheader("Edit a control")
by_code = {f"{c['code']} - {c['name']}": c for c in controls}
if by_code:
    picked = st.selectbox("Control", list(by_code))
    ctl = by_code[picked]
    with st.form("edit_control"):
        name = st.text_input("Name", ctl["name"])
        desc = st.text_area("Description", ctl["description"], height=120)
        owner = st.text_input("Owner", ctl["owner"])
        keywords = st.text_input("Keywords (comma separated)", ctl["keywords"])
        if st.form_submit_button("Save"):
            db.x(
                "UPDATE controls SET name=?, description=?, owner=?, keywords=? WHERE id=?",
                [name, desc, owner, keywords, ctl["id"]],
            )
            db.audit(actor, "control", ctl["id"], "control_edited", ctl["code"])
            st.success("Saved. Note: embeddings refresh on next database re-seed.")
            st.rerun()

st.subheader("Departments")
st.dataframe(
    [
        {
            "Department": d["name"],
            "Type": d["function_type"],
            "Head": d["head"],
            "Compliance team": d["compliance_team"],
        }
        for d in departments
    ],
    use_container_width=True,
    hide_index=True,
)
