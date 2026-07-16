"""Data Access Policy: personas, page visibility and capabilities.

This is the single source of truth for *who can see and do what*. It implements a
data-minimisation model: each persona is granted access only to the pages and
options relevant to their job, so a Control Owner never sees the Compliance Lead's
decision controls (and vice versa), and neither sees the IT Owner's user
administration. A Super User sees everything.

The policy is enforced in three layers, all reading from here:
  1. Navigation - `build_navigation()` filters the page registry per persona so
     pages outside a persona's policy are never even registered/reachable.
  2. In-page options - pages call `can(role, capability)` to show/hide controls.
  3. Backend - workflow/alignment call `can(...)` before mutating state, so
     gating is defence-in-depth, not merely cosmetic.

Personas here are a demo stand-in for authenticated identities. In production the
IT Owner's confirmation of a user maps to identity provisioning (SSO/OIDC group
assignment) and this policy maps to server-side RBAC.
"""

from __future__ import annotations

import streamlit as st

# ---- Personas ------------------------------------------------------------------
COMPLIANCE_LEAD = "Compliance Lead"
CONTROL_OWNER = "Control Owner"
IT_OWNER = "IT Owner"
SUPER_USER = "Super User"

ROLES = [COMPLIANCE_LEAD, CONTROL_OWNER, IT_OWNER, SUPER_USER]

# Personas that can be assigned to an end user by the IT Owner. Super User is an
# administrative break-glass identity, deliberately excluded from routine
# provisioning so it is not handed out as a normal working role.
ASSIGNABLE_ROLES = [COMPLIANCE_LEAD, CONTROL_OWNER, IT_OWNER]

ROLE_META: dict[str, dict[str, str]] = {
    COMPLIANCE_LEAD: {
        "icon": "🧑‍⚖️",
        "tagline": "Drives regulatory change through its lifecycle.",
        "data_scope": "Full compliance data: changes, assessments, gaps, remediation, "
        "oversight dashboards and controls. No user administration.",
    },
    CONTROL_OWNER: {
        "icon": "🔧",
        "tagline": "Executes remediation on the controls they own.",
        "data_scope": "Only what they need to deliver: their change workspace, gaps, "
        "the remediation board and the controls library. No management oversight, "
        "triage, feed settings or user administration.",
    },
    IT_OWNER: {
        "icon": "🛡️",
        "tagline": "Confirms users and owns the data access policy.",
        "data_scope": "Identity and access only: user confirmation, role assignment "
        "and the access-policy matrix. No compliance content, by data minimisation.",
    },
    SUPER_USER: {
        "icon": "👑",
        "tagline": "Break-glass administrator - sees and does everything.",
        "data_scope": "Unrestricted access to every page and every option across the "
        "whole platform.",
    },
}

# ---- Page registry -------------------------------------------------------------
# Ordered list of every page, with the navigation section it belongs to. Access is
# granted per persona in PAGE_ACCESS below.
PAGES: list[dict] = [
    {"key": "inbox", "path": "pages/0_Inbox.py", "title": "1 · Triage inbox",
     "icon": ":material/inbox:", "section": "Change workflow", "default": True},
    {"key": "change", "path": "pages/1_Change_Detail.py", "title": "2 · Work on a change",
     "icon": ":material/fact_check:", "section": "Change workflow"},
    {"key": "gaps", "path": "pages/3_Gap_Register.py", "title": "3 · Review gaps",
     "icon": ":material/rule:", "section": "Change workflow"},
    {"key": "board", "path": "pages/4_Remediation_Board.py", "title": "4 · Track remediation",
     "icon": ":material/view_kanban:", "section": "Change workflow"},
    {"key": "dashboard", "path": "pages/6_Compliance_Dashboard.py", "title": "Compliance dashboard",
     "icon": ":material/monitoring:", "section": "Oversight"},
    {"key": "team", "path": "pages/9_Team_Manager.py", "title": "Team manager",
     "icon": ":material/groups:", "section": "Oversight"},
    {"key": "audit", "path": "pages/10_Internal_Audit.py", "title": "Internal audit",
     "icon": ":material/policy:", "section": "Oversight"},
    {"key": "controls", "path": "pages/2_Controls_Library.py", "title": "Controls library",
     "icon": ":material/library_books:", "section": "Reference & settings"},
    {"key": "sources", "path": "pages/5_Sources.py", "title": "Regulatory feeds",
     "icon": ":material/rss_feed:", "section": "Reference & settings"},
    {"key": "users", "path": "pages/11_User_Access.py", "title": "User & access management",
     "icon": ":material/manage_accounts:", "section": "Administration"},
    {"key": "guide", "path": "pages/8_User_Guide.py", "title": "User guide",
     "icon": ":material/help:", "section": "Help"},
    {"key": "impl", "path": "pages/7_Implementation.py", "title": "How it's built",
     "icon": ":material/architecture:", "section": "Help"},
]

PAGES_BY_KEY = {p["key"]: p for p in PAGES}
SECTION_ORDER = ["Change workflow", "Oversight", "Reference & settings", "Administration", "Help"]

_ALL_KEYS = {p["key"] for p in PAGES}

# ---- Data Access Policy: pages each persona may reach --------------------------
PAGE_ACCESS: dict[str, set[str]] = {
    COMPLIANCE_LEAD: {
        "inbox", "change", "gaps", "board",
        "dashboard", "team", "audit",
        "controls", "sources",
        "guide", "impl",
    },
    CONTROL_OWNER: {
        "change", "gaps", "board",
        "controls",
        "guide", "impl",
    },
    IT_OWNER: {
        "users",
        "guide", "impl",
    },
    SUPER_USER: set(_ALL_KEYS),
}

# ---- Data Access Policy: capabilities (in-page options + backend actions) ------
# capability -> personas granted it. Everything not listed is denied.
CAPABILITIES: dict[str, set[str]] = {
    # Compliance decisions (Compliance Lead's exclusive remit).
    "manage_lifecycle": {COMPLIANCE_LEAD, SUPER_USER},
    "confirm_controls": {COMPLIANCE_LEAD, SUPER_USER},
    "confirm_routing": {COMPLIANCE_LEAD, SUPER_USER},
    "manage_recommendations": {COMPLIANCE_LEAD, SUPER_USER},
    "waive_task": {COMPLIANCE_LEAD, SUPER_USER},
    # Delivery actions (Control Owner + Compliance Lead).
    "run_assessment": {COMPLIANCE_LEAD, CONTROL_OWNER, SUPER_USER},
    "update_task": {COMPLIANCE_LEAD, CONTROL_OWNER, SUPER_USER},
    "add_task": {COMPLIANCE_LEAD, CONTROL_OWNER, SUPER_USER},
    "edit_controls": {COMPLIANCE_LEAD, CONTROL_OWNER, SUPER_USER},
    # Feed / database administration.
    "manage_sources": {COMPLIANCE_LEAD, SUPER_USER},
    # Compliance notifications in the sidebar.
    "view_notifications": {COMPLIANCE_LEAD, CONTROL_OWNER, SUPER_USER},
    # User & access administration (IT Owner's remit).
    "manage_users": {IT_OWNER, SUPER_USER},
}

# Human-readable labels for the policy matrix shown to the IT Owner / Super User.
CAPABILITY_LABELS: dict[str, str] = {
    "manage_lifecycle": "Move a change through the lifecycle",
    "confirm_controls": "Confirm / reject linked controls",
    "confirm_routing": "Confirm / reject department routing",
    "manage_recommendations": "Accept / edit / reject recommendations",
    "waive_task": "Waive a task (reason mandatory)",
    "run_assessment": "Run Tier 1 / Tier 2 assessment",
    "update_task": "Change a task's status",
    "add_task": "Add an ad-hoc task",
    "edit_controls": "Edit the controls library",
    "manage_sources": "Poll feeds / reset the database",
    "view_notifications": "See compliance notifications",
    "manage_users": "Confirm users & assign roles",
}


# ---- Queries -------------------------------------------------------------------
def current_role() -> str:
    """The persona the session is acting as (defaults to Compliance Lead)."""
    return st.session_state.get("role", COMPLIANCE_LEAD)


def can(role: str | None, capability: str) -> bool:
    """True if the persona is granted the capability by the access policy."""
    if role is None:
        role = current_role()
    return role in CAPABILITIES.get(capability, set())


def can_access_page(role: str, key: str) -> bool:
    return key in PAGE_ACCESS.get(role, set())


def accessible_page_keys(role: str) -> set[str]:
    return PAGE_ACCESS.get(role, set())


# ---- Navigation ----------------------------------------------------------------
def build_navigation(role: str) -> dict[str, list]:
    """Build the st.navigation section->pages dict, filtered to the persona.

    Pages outside the persona's Data Access Policy are never registered, so they
    cannot be reached even by direct navigation.
    """
    allowed = accessible_page_keys(role)
    sections: dict[str, list] = {}
    for meta in PAGES:
        if meta["key"] not in allowed:
            continue
        page = st.Page(
            meta["path"],
            title=meta["title"],
            icon=meta["icon"],
            default=bool(meta.get("default")),
        )
        sections.setdefault(meta["section"], []).append(page)
    # Preserve the intended section order.
    return {s: sections[s] for s in SECTION_ORDER if s in sections}


# ---- Sidebar persona selector --------------------------------------------------
def persona_selector() -> str:
    """Render the identity/persona picker at the top of the sidebar.

    Runs before st.navigation so the selected persona drives which pages are
    registered. Stores the choice in st.session_state["role"].
    """
    st.sidebar.title("📡 Regulatory Change Tracker")
    st.sidebar.caption("PoC for a regulated financial firm - FCA · CFTC · NFA · LME · CME · ICE")
    role = st.sidebar.radio(
        "Signed in as",
        ROLES,
        key="role",
        format_func=lambda r: f"{ROLE_META[r]['icon']} {r}",
        help="Demo stand-in for an authenticated identity. Each persona only sees the "
        "pages and options its Data Access Policy allows (data minimisation).",
    )
    meta = ROLE_META[role]
    st.sidebar.caption(f"**{meta['tagline']}**  \n🔎 _Data access:_ {meta['data_scope']}")
    st.sidebar.divider()
    return role
