"""User & access management: the IT Owner's workspace.

The IT Owner is responsible for *identity and access*, not compliance content.
Here they confirm new users, assign each user a persona (role), and manage the
Data Access Policy that maps personas to the pages and options each may use -
built on data minimisation, so every persona sees only what its job requires.

This page is reachable only by the IT Owner and the Super User (see the policy in
src/access.py); all mutations are additionally guarded by the `manage_users`
capability and written to the audit trail.
"""

import pandas as pd
import streamlit as st

from src import access, db
from src.app_common import bootstrap, sidebar

bootstrap()
actor = sidebar()
db.seed_users_if_empty()

can_manage = access.can(actor, "manage_users")

st.title("🛡️ User & access management")
st.caption(
    "Confirm users, assign each a persona, and review the Data Access Policy. Personas "
    "follow data minimisation: a Control Owner never sees the Compliance Lead's decision "
    "controls (and vice versa), the IT Owner sees no compliance content, and the Super "
    "User sees everything."
)

if not can_manage:
    st.warning("You do not have permission to manage users.")
    st.stop()


def _users(status: str | None = None) -> list[dict]:
    if status:
        return db.q("SELECT * FROM users WHERE status = ? ORDER BY name", [status])
    return db.q("SELECT * FROM users ORDER BY name")


def confirm_user(user_id: str, role: str) -> None:
    db.x(
        "UPDATE users SET role = ?, status = 'active', confirmed_by = ?, confirmed_at = ? WHERE id = ?",
        [role, actor, db.now(), user_id],
    )
    db.audit(actor, "user", user_id, "user_confirmed", f"role={role}")


def set_user_role(user_id: str, role: str) -> None:
    db.x("UPDATE users SET role = ? WHERE id = ?", [role, user_id])
    db.audit(actor, "user", user_id, "role_changed", f"role={role}")


def set_user_status(user_id: str, status: str, detail: str = "") -> None:
    db.x("UPDATE users SET status = ? WHERE id = ?", [status, user_id])
    db.audit(actor, "user", user_id, f"user_{status}", detail)


# ---- Verdict / snapshot --------------------------------------------------------
all_users = _users()
pending = [u for u in all_users if u["status"] == "pending"]
active = [u for u in all_users if u["status"] == "active"]
suspended = [u for u in all_users if u["status"] == "suspended"]

if pending:
    st.warning(f"**🟠 {len(pending)} user(s) awaiting confirmation.** Assign each a persona and confirm below.")
else:
    st.success("**🟢 No users are awaiting confirmation.** The directory is up to date.")

cols = st.columns(4)
for col, (label, value, help_text) in zip(
    cols,
    [
        ("Active users", len(active), "Confirmed users with an assigned persona"),
        ("Pending confirmation", len(pending), "Sign-ups awaiting an IT Owner decision"),
        ("Suspended", len(suspended), "Access revoked; retained for audit history"),
        ("Personas", len(access.ROLES), "Distinct access personas defined by the policy"),
    ],
    strict=True,
):
    col.metric(label, value, help=help_text)

# ---- Pending confirmations -----------------------------------------------------
st.markdown("#### Confirm pending users")
st.caption(
    "Verify the person and their job, then assign the least-privilege persona that lets "
    "them do their work. Confirmation grants access immediately and is audited."
)
if not pending:
    st.info("No pending users to confirm.")
for u in pending:
    with st.container(border=True):
        left, mid, right = st.columns([5, 3, 2])
        left.markdown(
            f"**{u['name']}**  \n{u['email'] or '-'}  \n"
            f"_Requested:_ {u['requested_role'] or '-'}"
        )
        if u["note"]:
            left.caption(u["note"])
        default_role = (
            u["requested_role"] if u["requested_role"] in access.ASSIGNABLE_ROLES else access.ASSIGNABLE_ROLES[0]
        )
        chosen = mid.selectbox(
            "Assign persona",
            access.ASSIGNABLE_ROLES,
            index=access.ASSIGNABLE_ROLES.index(default_role),
            key=f"role_{u['id']}",
            format_func=lambda r: f"{access.ROLE_META[r]['icon']} {r}",
        )
        mid.caption(access.ROLE_META[chosen]["data_scope"])
        if right.button("✅ Confirm", key=f"confirm_{u['id']}", width="stretch"):
            confirm_user(u["id"], chosen)
            st.rerun()
        if right.button("🚫 Decline", key=f"decline_{u['id']}", width="stretch"):
            set_user_status(u["id"], "suspended", "declined at confirmation")
            st.rerun()

# ---- User directory ------------------------------------------------------------
st.markdown("#### User directory")
st.caption("Everyone known to the platform, their persona and status.")
status_icon = {"active": "🟢 active", "pending": "🟠 pending", "suspended": "⚪ suspended"}
st.dataframe(
    pd.DataFrame(
        [
            {
                "Name": u["name"],
                "Email": u["email"] or "-",
                "Persona": u["role"] or (f"(requested {u['requested_role']})" if u["requested_role"] else "-"),
                "Status": status_icon.get(u["status"], u["status"]),
                "Confirmed by": u["confirmed_by"] or "-",
            }
            for u in all_users
        ]
    ),
    width="stretch",
    hide_index=True,
)

# ---- Manage an existing user ---------------------------------------------------
st.markdown("#### Manage an existing user")
manageable = [u for u in all_users if u["status"] in ("active", "suspended")]
if not manageable:
    st.info("No confirmed users to manage yet.")
else:
    by_label = {f"{u['name']} ({u['status']})": u for u in manageable}
    picked = st.selectbox("User", list(by_label))
    u = by_label[picked]
    c1, c2 = st.columns([3, 2])
    with c1:
        current = u["role"] if u["role"] in access.ASSIGNABLE_ROLES else access.ASSIGNABLE_ROLES[0]
        new_role = st.selectbox(
            "Persona",
            access.ASSIGNABLE_ROLES,
            index=access.ASSIGNABLE_ROLES.index(current),
            key="manage_role",
            format_func=lambda r: f"{access.ROLE_META[r]['icon']} {r}",
        )
        if st.button("Update persona", disabled=(new_role == u["role"])):
            set_user_role(u["id"], new_role)
            st.success(f"{u['name']} is now {new_role}.")
            st.rerun()
    with c2:
        st.write("")
        st.write("")
        if u["status"] == "active":
            if st.button("⛔ Suspend access", width="stretch"):
                set_user_status(u["id"], "suspended", "suspended by IT Owner")
                st.rerun()
        else:
            if st.button("♻️ Reactivate", width="stretch"):
                set_user_status(u["id"], "active", "reactivated by IT Owner")
                st.rerun()

# ---- Register a user -----------------------------------------------------------
with st.expander("➕ Register a new user (pending confirmation)"):
    name = st.text_input("Full name", key="new_user_name")
    email = st.text_input("Email", key="new_user_email")
    req = st.selectbox(
        "Requested persona", access.ASSIGNABLE_ROLES, key="new_user_role",
        format_func=lambda r: f"{access.ROLE_META[r]['icon']} {r}",
    )
    if st.button("Register", disabled=not name):
        uid = db.new_id()
        db.x(
            """INSERT INTO users
               (id, name, email, role, requested_role, status, created_at, confirmed_by, confirmed_at, note)
               VALUES (?, ?, ?, NULL, ?, 'pending', ?, NULL, NULL, ?)""",
            [uid, name, email or None, req, db.now(), "self-registered"],
        )
        db.audit(actor, "user", uid, "user_registered", f"requested {req}")
        st.success(f"{name} registered and awaiting confirmation.")
        st.rerun()

# ---- Data Access Policy --------------------------------------------------------
st.markdown("#### Data Access Policy")
st.caption(
    "The authoritative map of which persona may reach which page and perform which "
    "action. Built on data minimisation and enforced in navigation, in-page options "
    "and the backend."
)

tab_pages, tab_caps = st.tabs(["Page access", "Capabilities"])

with tab_pages:
    st.caption("✅ = the persona can open this page. Blank = hidden from navigation entirely.")
    rows = []
    for p in access.PAGES:
        row = {"Section": p["section"], "Page": p["title"]}
        for role in access.ROLES:
            row[role] = "✅" if access.can_access_page(role, p["key"]) else ""
        rows.append(row)
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

with tab_caps:
    st.caption("✅ = the persona is granted this action. Blank = denied (option hidden and backend rejects it).")
    rows = []
    for cap, label in access.CAPABILITY_LABELS.items():
        row = {"Action": label}
        granted = access.CAPABILITIES.get(cap, set())
        for role in access.ROLES:
            row[role] = "✅" if role in granted else ""
        rows.append(row)
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

with st.expander("ℹ️ How the personas are scoped (data minimisation)"):
    for role in access.ROLES:
        meta = access.ROLE_META[role]
        st.markdown(f"**{meta['icon']} {role}** — {meta['tagline']}  \n_{meta['data_scope']}_")
