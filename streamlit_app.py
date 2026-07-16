"""Regulatory Change Tracker - entry point: sectioned navigation router."""

import streamlit as st

st.set_page_config(page_title="Regulatory Change Tracker", page_icon="📡", layout="wide")

pg = st.navigation(
    {
        "Change workflow": [
            st.Page(
                "pages/0_Inbox.py",
                title="1 · Triage inbox",
                icon=":material/inbox:",
                default=True,
            ),
            st.Page(
                "pages/1_Change_Detail.py",
                title="2 · Work on a change",
                icon=":material/fact_check:",
            ),
            st.Page(
                "pages/3_Gap_Register.py",
                title="3 · Review gaps",
                icon=":material/rule:",
            ),
            st.Page(
                "pages/4_Remediation_Board.py",
                title="4 · Track remediation",
                icon=":material/view_kanban:",
            ),
        ],
        "Oversight": [
            st.Page(
                "pages/6_Compliance_Dashboard.py",
                title="Compliance dashboard",
                icon=":material/monitoring:",
            ),
            st.Page(
                "pages/9_Team_Manager.py",
                title="Team manager",
                icon=":material/groups:",
            ),
            st.Page(
                "pages/10_Internal_Audit.py",
                title="Internal audit",
                icon=":material/policy:",
            ),
        ],
        "Reference & settings": [
            st.Page(
                "pages/2_Controls_Library.py",
                title="Controls library",
                icon=":material/library_books:",
            ),
            st.Page(
                "pages/5_Sources.py",
                title="Regulatory feeds",
                icon=":material/rss_feed:",
            ),
        ],
        "Help": [
            st.Page(
                "pages/8_User_Guide.py",
                title="User guide",
                icon=":material/help:",
            ),
            st.Page(
                "pages/7_Implementation.py",
                title="How it's built",
                icon=":material/architecture:",
            ),
        ],
    }
)
pg.run()
