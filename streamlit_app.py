"""Regulatory Change Tracker - entry point: persona-aware navigation router.

The persona is chosen in the sidebar before navigation is built, so the Data
Access Policy in src/access.py decides which pages are even registered for the
signed-in persona (data minimisation). Per-page options and backend actions are
gated by the same policy.
"""

import streamlit as st

from src import access

st.set_page_config(page_title="Regulatory Change Tracker", page_icon="📡", layout="wide")

# Pick the persona first; this sets st.session_state["role"].
role = access.persona_selector()

# Register only the pages this persona's policy allows, then run the selection.
pg = st.navigation(access.build_navigation(role))
pg.run()
