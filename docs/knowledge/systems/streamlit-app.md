---
type: system
title: Streamlit application
description: The multi-page Streamlit app that hosts the entire Regulatory Change Tracker - UI, workflow enforcement and role-based demo access.
resource: https://github.com/streamlit/streamlit
tags: [system, streamlit, ui]
timestamp: 2026-07-10
---

# Streamlit application

Single deployable unit running on Streamlit Community Cloud. The entrypoint
(`streamlit_app.py`) is a thin `st.navigation` router that registers all pages with
titles/icons and groups the sidebar into four sections:

- **Change workflow** (numbered lifecycle steps): 1 Triage inbox (default),
  2 Work on a change, 3 Review gaps, 4 Track remediation.
- **Oversight**: Compliance dashboard, Team manager, Internal audit.
- **Reference & settings**: Controls library, Regulatory feeds.
- **Help**: User guide, How it's built.

Page scripts live under `pages/` and are no longer auto-discovered by filename;
ordering and labels come from `st.Page(...)`. `st.set_page_config` is called once in
the entrypoint. Each page still calls `bootstrap()` / `sidebar()` itself.

- Uses `st.dialog` for edit/confirm modals and `@st.fragment` for partial board reruns.
- `st.cache_resource` holds the embedding model and the seeded database bootstrap;
  `st.cache_data` (TTL 30 min) throttles the auto-poll.
- A sidebar role switcher (Compliance Lead / Control Owner) stands in for real auth.
- The Oversight pages are read-only management/assurance lenses over the same data:
  the Compliance dashboard (CCO / Global Head / Head of Compliance / Team Manager
  *View as* lenses), a dedicated Team manager page (team roster, workload and a
  random quality-assurance sample of completed work) and an Internal audit page
  (independent exception testing, sample-based vouching and the full audit trail).
- Workflow gates (recommendation review before remediating; all tasks closed before
  compliant) are enforced in `src/workflow.py`.

See the [technical architecture diagram](../../architecture-technical.md) and the
[functional architecture](../../architecture-functional.md).
