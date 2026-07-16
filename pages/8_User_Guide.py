"""User guide: per-role quick starts, lifecycle walkthrough, reference tables."""

import streamlit as st

from src.app_common import bootstrap, sidebar

bootstrap()
actor = sidebar()

st.title("📖 User guide")
st.caption(
    "Everything you need to get productive fast. Pick your role below for a quick start "
    "and a detailed walkthrough, or jump to the reference section at the bottom for the "
    "page map, permissions matrix, glossary and troubleshooting."
)

# ======================================================================================
# The platform in 60 seconds
# ======================================================================================
st.header("The platform in 60 seconds")

st.markdown(
    """
The tracker watches **UK FCA publications, US CFTC and NFA feeds, and LME/CME/ICE
exchange notices** (rule filings and disciplinary actions), and for each relevant
change walks it through a fixed lifecycle until the firm is demonstrably compliant:

1. **The system reads** - feeds are polled, duplicates removed, and every new item is
   scored against the firm's control library (Tier 1, free). Promising items get an
   LLM impact assessment (Tier 2) that drafts control links, department routing, gaps
   and recommendations.
2. **Humans decide** - the **Compliance Lead** confirms or rejects everything the AI
   proposes, and accepted recommendations become **remediation tasks**.
3. **Owners deliver** - **Control Owners** work the tasks to done; once every task is
   done or waived, the change is marked **compliant**.

Nothing the AI produces is binding, and every decision is written to an append-only
audit trail.
"""
)

col_diagram, col_stages = st.columns([2, 3])

with col_diagram:
    st.graphviz_chart(
        """
digraph lifecycle {
    rankdir=TB;
    node [shape=box, style="rounded,filled", fillcolor="#eef3fb", fontname="Helvetica", fontsize=11];
    edge [fontname="Helvetica", fontsize=9];

    new -> triaged -> assessing -> aligning -> remediating -> compliant;
    new -> dismissed [style=dashed];
    triaged -> dismissed [style=dashed];
    assessing -> dismissed [style=dashed];
    aligning -> dismissed [style=dashed];
    dismissed -> new [label="reopen", style=dashed];

    compliant [fillcolor="#e8f5e9"];
    dismissed [fillcolor="#f8e0e0"];
}
"""
    )

with col_stages:
    st.markdown(
        """
| Stage | What happens here | Exit criteria |
| --- | --- | --- |
| 🆕 **New** | Change detected by polling (or added manually) and Tier 1-scored | Lead judges it plausibly relevant → *triaged*, or not applicable → *dismissed* |
| 📋 **Triaged** | Accepted as relevant; awaiting assessment | Assessment work begins → *assessing* |
| 🔎 **Assessing** | Tier 1/Tier 2 run; proposed control links confirmed or rejected | Control picture is settled → *aligning* |
| 🧭 **Aligning** | Department routing confirmed; gaps and recommendations reviewed | **Gate:** every recommendation accepted, edited or rejected → *remediating* |
| 🛠️ **Remediating** | Tasks (from accepted recommendations + ad-hoc) are worked | **Gate:** every task *done* or *waived* → *compliant* |
| ✅ **Compliant** | Change closed with full audit trail | Terminal |
| 🚫 **Dismissed** | Not applicable to the firm | Can be reopened to *new* if circumstances change |
"""
    )

st.info(
    "**The two gates to remember:** a change cannot move to *remediating* while any "
    "recommendation is still `proposed`, and cannot move to *compliant* while any task "
    "is not `done` or `waived`. If a lifecycle button refuses, one of these gates is "
    "the reason - the error message tells you how many items are outstanding.\n\n"
    "**Demo tip:** a fresh database ships with pre-canned examples already parked in "
    "every stage (including dismissed), with mixed task lanes and recommendation "
    "decisions so the inbox, gap register, remediation board and dashboard are "
    "populated. Use **Sources → Reset database** to restore them."
)

# ======================================================================================
# Role guides
# ======================================================================================
st.header("Guides by role")
st.caption(
    "Switch *Acting as* in the sidebar (Compliance Lead / Control Owner) to make the "
    "matching controls appear throughout the app. Dashboard lenses are chosen with the "
    "*View as* selector on the Compliance Dashboard page itself."
)

tab_lead, tab_owner, tab_dash, tab_dept, tab_system = st.tabs(
    [
        "🧑‍⚖️ Compliance Lead",
        "🔧 Control Owner",
        "📊 Dashboard users",
        "🏢 Department compliance teams",
        "🤖 System (automated)",
    ]
)

# ---- Compliance Lead -----------------------------------------------------------------
with tab_lead:
    st.subheader("Compliance Lead")
    st.markdown(
        "You drive every change through the lifecycle: triage the inbox, confirm or "
        "reject what the AI proposes, and decide what becomes real remediation work. "
        "All accept/confirm/reject controls in the app appear only when *Acting as* is "
        "set to **Compliance Lead**."
    )

    st.success(
        """
**Your first 10 minutes**
1. Set *Acting as* to **Compliance Lead** in the sidebar.
2. Open the **Inbox** and filter status to `new` - this is your triage queue.
3. Open one change, read the *Source* tab, and click **Move to triaged** (or **dismissed**).
4. On the *Assessment* tab, run **Tier 2** and confirm/reject the proposed control links.
5. On the *Gaps & recommendations* tab, **✔ Accept** one recommendation - watch a
   pre-assigned task appear on the *Tasks* tab. That's the whole job in miniature.
"""
    )

    with st.expander("Step 1 - Monitor the inbox", expanded=False):
        st.markdown(
            """
- The **Inbox** (default page) lists all changes in flight with their jurisdiction,
  category, Tier 1 top score, open gaps and open tasks. Use the **status,
  jurisdiction and source filters** to focus - e.g. only `new` UK items awaiting
  triage.
- Missed something in the feeds? **➕ Add change manually** pastes a publication in;
  it is deduplicated, stored and Tier 1-scored immediately.
- Feeds auto-poll when the **Sources** page is visited (throttled to once per
  30 minutes). To force a fetch, use **🔄 Poll sources now** on that page.
"""
        )

    with st.expander("Step 2 - Triage a change (new → triaged / dismissed)"):
        st.markdown(
            """
- Open the change to reach **Change Detail** and read the *Source* tab (summary and
  full text).
- Use the lifecycle buttons at the top:
  - **Move to triaged** if the change plausibly applies to the firm.
  - **Move to dismissed** if it does not. Dismissed is not final - a dismissed change
    can be reopened to *new* later.
- Triage is a relevance judgement, not an impact assessment - err on the side of
  triaging and let the assessment settle the question.
"""
        )

    with st.expander("Step 3 - Run and review the assessment (triaged → assessing)"):
        st.markdown(
            """
- On the *Assessment* tab:
  - **▶ Run Tier 1** - free semantic match against the control library (usually
    already done automatically). Each linked control shows its semantic score plus
    any keyword rule boost.
  - **▶ Run Tier 2** - the LLM impact assessment. It drafts a severity, an impact
    summary, control links, department routing, gaps and recommendations in one go.
    Without an API key it falls back to curated fixtures, so the flow always works.
- Review the **linked controls**: **✔ Confirm** the ones that genuinely relate,
  **✖ Reject** the noise. Every decision is audited.
- **Move to assessing** while this review is in progress, then onward once the
  control picture is settled.
"""
        )

    with st.expander("Step 4 - Confirm department routing (assessing → aligning)"):
        st.markdown(
            """
- On the *Departments* tab, Tier 2 usually pre-routes; otherwise click
  **▶ Route to departments**. Each suggestion carries a confidence score and a
  rationale explaining why that department is implicated.
- **✔ Confirm** or **✖ Reject** each routing. Confirming issues a notification to
  that department's compliance team (visible under **🔔 Notifications** in the
  sidebar).
"""
        )

    with st.expander("Step 5 - Review gaps and recommendations (the aligning gate)"):
        st.markdown(
            """
- On the *Gaps & recommendations* tab, each gap states what the regulation
  **requires**, the firm's **current state**, and the specific **changes required**
  (with regulatory references and deadlines where stated).
- For every recommendation, choose exactly one:
  - **✔ Accept** - a remediation task is created automatically, pre-assigned to the
    head of the change's top confirmed department (falling back to the highest-confidence
    suggested one).
  - **✏️ Edit** - adjust the wording or the effort estimate (small / medium / large)
    before accepting.
  - **✖ Reject** - a written reason is mandatory and recorded in the audit trail.
- **This is the gate:** the change cannot move to *remediating* while any
  recommendation is still `proposed`.
"""
        )

    with st.expander("Step 6 - Drive remediation to compliant"):
        st.markdown(
            """
- Track work on the change's *Tasks* tab, or firm-wide on the **Remediation Board**.
- Add **ad-hoc tasks** (Tasks tab → *➕ Add ad-hoc task*) where remediation needs
  work beyond the recommendations.
- **Waiving** a task is done with the **🏳️ Waive** button on the change's *Tasks*
  tab - Compliance Lead only, with a mandatory documented reason (both enforced).
  The Remediation Board deliberately offers no waive move.
- Once every task is `done` or `waived`, click **Move to compliant**. The change
  closes with its complete history on the *Audit trail* tab.
"""
        )

    with st.expander("Housekeeping that pays off"):
        st.markdown(
            """
- **Controls Library** - keep control names, descriptions, owners and keywords
  current. Keywords feed the Tier 1 rule boosts, so better keywords mean better
  automatic matching.
- **Gap Register** - the cross-change view of every gap, filterable by department,
  category, severity and recommendation status. Useful for spotting the same gap
  recurring across regulations.
- **Sources** - manage the regulator and exchange feeds, reload demo fixtures, or
  reset the database.
"""
        )

# ---- Control Owner -------------------------------------------------------------------
with tab_owner:
    st.subheader("Control Owner")
    st.markdown(
        "You execute the remediation. Tasks arrive **pre-assigned**: when the "
        "Compliance Lead accepts a recommendation, a task is created for the head of "
        "the department confirmed as responsible for the change."
    )

    st.success(
        """
**Your first 10 minutes**
1. Set *Acting as* to **Control Owner** in the sidebar.
2. Open the **Remediation Board** and filter **Owner** to your name (or filter by
   your department).
3. Pick a task in the *Open* lane and move it to **in_progress** with the selector
   on the card.
4. Click **Open change** on the card to read the full regulatory context - source
   text, the gap being closed, and any deadline.
5. When the work is complete, move the task to **done**. That's the core loop.
"""
    )

    with st.expander("Find and understand your tasks", expanded=False):
        st.markdown(
            """
- The **Remediation Board** lays tasks out in lanes:
  *📥 Open → 🏃 In progress → ⛔ Blocked → ✅ Done / 🏳️ Waived*. Filter by **Owner**
  or **Department** to see just your work.
- Every card links back to its change via **Open change** - always read the context
  before starting: the *Source* tab has the regulation text, the *Gaps &
  recommendations* tab shows exactly which gap your task closes and any regulatory
  deadline.
- Tasks can also be worked from the *Tasks* tab of the change itself; both views
  update the same task.
"""
        )

    with st.expander("Work a task"):
        st.markdown(
            """
- Move to **in_progress** when you start, so managers see accurate workload.
- Hit a dependency or an issue? Move to **blocked** - blocked tasks surface on the
  Head of Compliance and Team Manager dashboards, which is how you get help.
- When the work is complete and evidence is recorded, move to **done**. Completing
  the last task on a gap closes that gap automatically.
- Every move you make is written to the audit trail with your role, the action and a
  timestamp. Closing tasks is what ultimately lets the change reach *compliant*.
"""
        )

    with st.expander("What you cannot do (by design)"):
        st.markdown(
            """
- **Lifecycle transitions** on the change (triage, dismiss, move to compliant) are
  Compliance Lead actions - the buttons only render for that role.
- **Accepting, editing or rejecting recommendations** is a Compliance Lead decision.
- **Waiving** a task requires the Compliance Lead role and a documented reason -
  both are enforced by the app. If you believe a task should be waived, raise it
  with the Lead rather than marking it done.
"""
        )

# ---- Dashboard users -------------------------------------------------------------------
with tab_dash:
    st.subheader("Compliance Dashboard lenses")
    st.markdown(
        "The **Compliance Dashboard** page serves four management personas through a "
        "single *View as* selector at the top of that page. Each lens is **explanatory, "
        "not just a data dump**: it opens with a colour-coded **verdict** (the one-line "
        "'so what' for your role), then a prioritised **✅ Do next** panel that jumps you "
        "straight to the change or page that needs action, and only then the supporting "
        "KPIs and detail (with the exploratory charts tucked into an *Explore the "
        "underlying data* expander). Every number still links back to its underlying "
        "change via **Open →**, so evidence is one click away."
    )

    st.markdown(
        """
| Lens | Question it answers | What it shows |
| --- | --- | --- |
| **Chief Compliance Officer** | What is the firm's regulatory posture, and what is the capability worth? | Active changes, high/critical count, open gaps, overdue tasks, compliance-readiness %, pipeline chart, gap severity by department, deadline table, plus an **ROI panel** (changes auto-triaged, AI assessments, analyst hours saved, AI spend, return on spend) |
| **Global Head of Compliance** | Which business areas carry the load, and is the automation cost-efficient? | Departments impacted, gaps/tasks by department, department scorecard with worst gap severity and overdue counts, plus a **cost-efficiency panel** (analyst hours saved, AI spend, net value freed, return on spend) |
| **Head of Compliance** | What is stuck and what needs a decision? | Untriaged changes, changes blocked at the review gate, per-change blocker list, deadline watch |
| **Compliance Team Manager** | What does the team work on today? | Recommendation review queue (severity-ordered), team task queue with owner/status filters, workload-by-owner chart |
"""
    )

    with st.expander("Suggested routines", expanded=False):
        st.markdown(
            """
- **CCO** - open the dashboard before a board or ExCo meeting; the *Where the risk
  is concentrating* shortlist is what a board pack would lead with, and the *Return
  on investment* panel is the answer to "what is this capability costing us and
  what is it saving?" (figures are clearly-labelled illustrative estimates).
- **Global Head** - scan the department scorecard weekly; a department with rising
  open gaps and overdue tasks is where to add capacity, and the *cost-efficiency*
  panel supports the case for redeploying analyst time freed by the automation.
- **Head of Compliance** - work the pipeline daily: anything *untriaged* needs a
  triage decision, anything *blocked at the review gate* needs its recommendations
  reviewed, and the deadline watch flags dated regulatory obligations.
- **Team Manager** - clear the recommendation review queue first (each accept
  creates a pre-assigned task; each reject needs a reason), then rebalance the task
  queue using the workload-by-owner chart.
"""
        )

# ---- Department compliance teams ---------------------------------------------------------
with tab_dept:
    st.subheader("Department compliance teams")
    st.markdown(
        "Department compliance teams (e.g. Clearing Compliance, Markets Compliance, "
        "Central Compliance) receive routed work rather than driving the lifecycle."
    )

    with st.expander("How work reaches your team", expanded=True):
        st.markdown(
            """
1. The Tier 2 assessment (or the embedding router) suggests which departments a
   change touches, each with a confidence score and rationale.
2. When the Compliance Lead **confirms** a routing, a notification is issued to your
   department's compliance team - visible in the sidebar under **🔔 Notifications**.
3. When a recommendation is **accepted**, the resulting task arrives pre-assigned to
   your department head when yours is the top confirmed department for the change.
"""
        )

    with st.expander("What to do with a notification"):
        st.markdown(
            """
- Open the referenced change and read the *Departments* tab rationale - it explains
  why the change landed on your department.
- Check the *Gaps & recommendations* tab for gaps routed to your department, and the
  *Tasks* tab for work assigned to your department head.
- Track ongoing load on the **Gap Register** (filter by your department) and the
  **Remediation Board** (filter by department).
"""
        )

# ---- System ---------------------------------------------------------------------------------
with tab_system:
    st.subheader("System (automated)")
    st.markdown(
        "The automated pipeline does the reading so humans only do the deciding. It "
        "never makes a binding decision: everything it produces arrives as a "
        "*suggestion* for the Compliance Lead to confirm or reject."
    )

    st.markdown(
        """
#### What runs automatically
1. **Polling** - configured RSS feeds (FCA, CFTC, NFA), JSON listing APIs (LME,
   CME, ICE, Federal Register) and page monitors are polled when the Sources page
   is visited, throttled to once per 30 minutes (or on demand via **Poll now**).
2. **Dedupe** - each item is hashed (SHA-256 of title + summary + body text + URL);
   re-polls never create duplicate changes.
3. **Tier 1 scoring (free)** - every new change is embedded in-process (Model2Vec)
   and ranked against the control library by cosine similarity, plus regex rule
   boosts for domain keywords. This sets the change's priority and the top score
   shown in the Inbox.
4. **Tier 2 gating** - only changes scoring above the relevance threshold are
   flagged for LLM assessment; a human can always run Tier 2 manually regardless.
5. **Tier 2 assessment (LLM, on demand)** - drafts the impact summary, control
   links, department routing, gaps, required changes and recommendations as a
   schema-validated result. Without an API key it falls back to curated fixtures so
   the demo works end to end.
6. **Notifications & audit** - confirmed routings notify department compliance
   teams, and every state change writes an append-only `audit_events` row.

See the **Implementation** page for the architecture diagram, model details, a live
matching playground and the design-decision rationale behind this pipeline.
"""
    )

# ======================================================================================
# Reference
# ======================================================================================
st.header("Reference")

with st.expander("🗺️ Page map - what each page is for"):
    st.markdown(
        """
The sidebar groups pages into four sections. **Change workflow** is numbered 1-4 and
follows the order you work a regulatory change; the other sections support that work.

**Change workflow** - the day-to-day loop, in order

| Page | What it's for | Used mostly by |
| --- | --- | --- |
| **1 · Triage inbox** (default page) | All changes in flight: status / jurisdiction / source filters, Tier 1 scores, open gaps/tasks, add change manually | Compliance Lead |
| **2 · Work on a change** | Take a single change end to end: Source, Assessment, Departments, Gaps & recommendations, Tasks, Audit trail | Everyone |
| **3 · Review gaps** | Firm-wide view of every gap, filterable by department, category, severity, recommendation status | Lead, department teams |
| **4 · Track remediation** | Board of all tasks: Open → In progress → Blocked → Done / Waived, filter by owner/department | Control Owners |

**Oversight**

| Page | What it's for | Used mostly by |
| --- | --- | --- |
| **Compliance dashboard** | Management views via four *View as* lenses (CCO, Global Head, Head of Compliance, Team Manager) | Management |

**Reference & settings**

| Page | What it's for | Used mostly by |
| --- | --- | --- |
| **Controls library** | Browse and edit internal controls (name, description, owner, keywords) and departments | Compliance Lead |
| **Regulatory feeds** | Regulator/exchange feed management (FCA, CFTC, NFA, LME, CME, ICE), poll now, demo fixtures, database reset | Compliance Lead / admin |

**Help**

| Page | What it's for | Used mostly by |
| --- | --- | --- |
| **User guide** | This page | Everyone |
| **How it's built** | Architecture, AI pipeline, cost model, productionisation notes | Technical audiences |
"""
    )

with st.expander("🔐 Who can do what - permissions at a glance"):
    st.markdown(
        """
| Action | Compliance Lead | Control Owner |
| --- | :-: | :-: |
| Move a change through the lifecycle | ✅ | ❌ (buttons hidden) |
| Confirm / reject linked controls | ✅ | 👁 view only |
| Confirm / reject department routing | ✅ | 👁 view only |
| Accept / edit / reject recommendations | ✅ | 👁 view only |
| Run Tier 1 / Tier 2 assessment | ✅ | ✅ |
| Change a task's status (open / in progress / blocked / done) | ✅ | ✅ |
| Waive a task (reason mandatory) | ✅ | ❌ (enforced) |
| Add an ad-hoc task | ✅ | ✅ |
| Edit the controls library | ✅ | ✅ |
| Poll sources / reset the database | ✅ | ✅ |

Roles here are a demo-level switcher (the sidebar radio), not authentication - the
selected role is recorded as the actor on every audit event.
"""
    )

with st.expander("📚 Glossary"):
    st.markdown(
        """
| Term | Meaning |
| --- | --- |
| **Change** | One regulatory publication (e.g. an FCA policy statement) being tracked through the lifecycle |
| **Tier 1** | Free, in-process semantic match of a change against the control library (embeddings + keyword rule boosts); produces a score and priority |
| **Tier 2** | LLM impact assessment; drafts severity, summary, control links, routing, gaps and recommendations - all as suggestions |
| **Control** | An internal control in the firm's library, owned by a department, with keywords that boost Tier 1 matching |
| **Linked control** | A control the assessment believes the change affects; status `suggested` → `confirmed` / `rejected` by the Lead |
| **Routing / alignment** | A suggested link between a change and a department, with confidence and rationale; confirming notifies that department |
| **Gap** | A shortfall between what the regulation requires and the firm's current state; categorised (process / workflow / tooling / control) and severity-rated |
| **Required change** | A specific, referenced obligation inside a gap (often with a regulatory deadline) |
| **Recommendation** | A proposed remediation for a gap; `proposed` → accepted (becomes a task), edited then accepted, or rejected with a reason |
| **Task** | A unit of remediation work: `open` → `in_progress` → (`blocked`) → `done`, or `waived` with a reason |
| **Waive** | Closing a task without doing it - Compliance Lead only, with a mandatory documented reason |
| **Severity** | 🟢 low · 🟡 medium · 🟠 high · 🔴 critical |
| **Audit trail** | Append-only log of every action: actor, action, detail, timestamp - shown on each change's *Audit trail* tab |
"""
    )

with st.expander("🛟 Troubleshooting & FAQ"):
    st.markdown(
        """
**I can't see the Move to / Confirm / Accept buttons.**
Your *Acting as* role in the sidebar is **Control Owner**. Switch to
**Compliance Lead** - decision controls only render for that role.

**"Cannot move to remediating - N recommendation(s) still awaiting review."**
That's the review gate. Open the *Gaps & recommendations* tab and accept, edit or
reject every recommendation still marked `proposed`.

**"Cannot move to compliant - N task(s) still open."**
That's the completion gate. Every task on the change must be `done` or `waived`
(waiving needs a reason). Check the *Tasks* tab or the Remediation Board.

**Tier 2 says "fixture fallback - no API key".**
No LLM key is configured, so Tier 2 returns curated fixture assessments instead of
live LLM output. The workflow behaves identically; results are canned.

**A change I expected isn't in the Inbox.**
Feeds auto-poll at most every 30 minutes - use **🔄 Poll sources now** on the
Sources page to force a fetch. Re-polls never duplicate items (content-hash dedupe).
If it's still missing, add it with **➕ Add change manually** on the Inbox.

**I dismissed a change by mistake.**
Dismissed isn't final: open the change and move it back to *new* (Compliance Lead).

**Why did a task appear assigned to me?**
The Compliance Lead accepted a recommendation on a change routed to your
department - tasks are pre-assigned to the head of the change's top confirmed
department. Click **Open change** on the task card for the full context.

**Where do I see who did what?**
Every change has an *Audit trail* tab listing every action with actor, detail and
timestamp - including task moves, rejections (with reasons) and lifecycle
transitions.
"""
    )
