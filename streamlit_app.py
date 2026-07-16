"""Regulatory Change Tracker - entry point: sectioned navigation router."""

import streamlit as st

st.set_page_config(page_title="Regulatory Change Tracker", page_icon="📡", layout="wide")

pg = st.navigation(
    {
        "Workflow": [
            st.Page("pages/0_Inbox.py", title="Inbox", icon="📡", default=True),
            st.Page("pages/1_Change_Detail.py", title="Change Detail", icon="🔎"),
            st.Page("pages/3_Gap_Register.py", title="Gap Register", icon="🕳️"),
            st.Page("pages/4_Remediation_Board.py", title="Remediation Board", icon="🛠️"),
            st.Page("pages/6_Compliance_Dashboard.py", title="Compliance Dashboard", icon="📊"),
            st.Page("pages/2_Controls_Library.py", title="Controls Library", icon="🗂️"),
            st.Page("pages/5_Sources.py", title="Sources", icon="📶"),
        ],
        "Information": [
            st.Page("pages/8_User_Guide.py", title="User Guide", icon="📖"),
            st.Page("pages/7_Implementation.py", title="Implementation", icon="🧱"),
        ],
    }
)
pg.run()
