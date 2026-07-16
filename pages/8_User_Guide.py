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
   done or waived, the change is marked **closed**.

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

    new -> relevant -> assessing -> reviewing -> in_progress -> closed;
    new -> not_applicable [style=dashed];
    relevant -> not_applicable [style=dashed];
    assessing -> not_applicable [style=dashed];
    reviewing -> not_applicable [style=dashed];
    not_applicable -> new [label="reopen", style=dashed];

    in_progress [label="in progress"];
    not_applicable [label="not applicable"];

    closed [fillcolor="#e8f5e9"];
    not_applicable [fillcolor="#f8e0e0"];
}
"""
    )

with col_stages:
    st.markdown(
        """
| Stage | What happens here | Exit criteria |
| --- | --- | --- |
| 🆕 **New** | Change detected by polling (or added manually) and Tier 1-scored | Lead judges it plausibly relevant → *Relevant*, or not applicable → *Not Applicable* |
| 📋 **Relevant** | Accepted as relevant; awaiting assessment | Assessment work begins → *Assessing* |
| 🔎 **Assessing** | Tier 1/Tier 2 run; proposed control links confirmed or rejected | Control picture is settled → *Reviewing* |
| 🧭 **Reviewing** | Department routing confirmed; gaps and recommendations reviewed | **Gate:** every recommendation accepted, edited or rejected → *In Progress* |
| 🛠️ **In Progress** | Tasks (from accepted recommendations + ad-hoc) are worked | **Gate:** every task *done* or *waived* → *Closed* |
| ✅ **Closed** | Change closed with full audit trail | Terminal |
| 🚫 **Not Applicable** | Not applicable to the firm | Can be reopened to *New* if circumstances change |
"""
    )

st.info(
    "**The two gates to remember:** a change cannot move to *In Progress* while any "
    "recommendation is still `proposed`, and cannot move to *Closed* while any task "
    "is not `done` or `waived`. If a lifecycle button refuses, one of these gates is "
    "the reason - the error message tells you how many items are outstanding.\n\n"
    "**Demo tip:** a fresh database ships with pre-canned examples already parked in "
    "every stage (including Not Applicable), with mixed task lanes and recommendation "
    "decisions so the inbox, gap register, remediation board and dashboard are "
    "populated. Use **Sources → Reset database** to restore them."
)

# ======================================================================================
# Role guides
# ======================================================================================
st.header("Guides by role")
st.caption(
    "Switch *Signed in as* in the sidebar to become a persona. A **Data Access Policy** "
    "(data minimisation) then decides what you see: the Compliance Lead drives the "
    "workflow, the Control Owner only sees delivery pages and options, the IT Owner sees "
    "user administration but no compliance content, and the Super User sees everything. "
    "Pages outside your persona's policy are hidden from the sidebar entirely. Dashboard "
    "lenses are chosen with the *View as* selector on the Compliance Dashboard page."
)

(
    tab_lead, tab_owner, tab_it, tab_super, tab_dash, tab_mgr, tab_audit, tab_dept, tab_system
) = st.tabs(
    [
        "🧑‍⚖️ Compliance Lead",
        "🔧 Control Owner",
        "🛡️ IT Owner",
        "👑 Super User",
        "📊 Dashboard users",
        "👥 Team manager",
        "🔍 Internal auditor",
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
        "All accept/confirm/reject controls in the app appear only when *Signed in as* is "
        "set to **Compliance Lead**."
    )

    st.success(
        """
**Your first 10 minutes**
1. Set *Signed in as* to **Compliance Lead** in the sidebar.
2. Open the **Inbox** and filter status to `new` - this is your triage queue.
3. Open one change, read the *Source* tab, and click **Move to Relevant** (or **Not Applicable**).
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

    with st.expander("Step 2 - Triage a change (new → Relevant / Not Applicable)"):
        st.markdown(
            """
- Open the change to reach **Change Detail** and read the *Source* tab (summary and
  full text).
- Use the lifecycle buttons at the top:
  - **Move to Relevant** if the change plausibly applies to the firm.
  - **Move to Not Applicable** if it does not. Not Applicable is not final - such a
    change can be reopened to *New* later.
- Triage is a relevance judgement, not an impact assessment - err on the side of
  marking relevant and let the assessment settle the question.
"""
        )

    with st.expander("Step 3 - Run and review the assessment (Relevant → Assessing)"):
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
- **Move to Assessing** while this review is in progress, then onward once the
  control picture is settled.
"""
        )

    with st.expander("Step 4 - Confirm department routing (Assessing → Reviewing)"):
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

    with st.expander("Step 5 - Review gaps and recommendations (the Reviewing gate)"):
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
- **This is the gate:** the change cannot move to *In Progress* while any
  recommendation is still `proposed`.
"""
        )

    with st.expander("Step 6 - Drive remediation to Closed"):
        st.markdown(
            """
- Track work on the change's *Tasks* tab, or firm-wide on the **Remediation Board**.
- Add **ad-hoc tasks** (Tasks tab → *➕ Add ad-hoc task*) where remediation needs
  work beyond the recommendations.
- **Waiving** a task is done with the **🏳️ Waive** button on the change's *Tasks*
  tab - Compliance Lead only, with a mandatory documented reason (both enforced).
  The Remediation Board deliberately offers no waive move.
- Once every task is `done` or `waived`, click **Move to Closed**. The change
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
1. Set *Signed in as* to **Control Owner** in the sidebar.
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
  timestamp. Closing tasks is what ultimately lets the change reach *Closed*.
"""
        )

    with st.expander("What you cannot do (by design)"):
        st.markdown(
            """
- **Lifecycle transitions** on the change (triage, mark not applicable, move to
  Closed) are Compliance Lead actions - the buttons only render for that role.
- **Accepting, editing or rejecting recommendations** is a Compliance Lead decision.
- **Waiving** a task requires the Compliance Lead role and a documented reason -
  both are enforced by the app. If you believe a task should be waived, raise it
  with the Lead rather than marking it done.
"""
        )

# ---- IT Owner --------------------------------------------------------------------------
with tab_it:
    st.subheader("IT Owner")
    st.markdown(
        "You own **identity and access**, not compliance content. Your job is to confirm "
        "who may use the platform, assign each person the least-privilege persona for their "
        "role, and maintain the **Data Access Policy**. By data minimisation you see the "
        "**User & access management** page (plus this guide) and nothing else - no changes, "
        "gaps, tasks, dashboards or controls."
    )

    st.success(
        """
**Your first 10 minutes**
1. Set *Signed in as* to **IT Owner** in the sidebar.
2. Open **User & access management** (Administration section).
3. Work the **Confirm pending users** list: verify each person, pick the
   least-privilege persona that lets them do their job, and click **✅ Confirm**
   (or **🚫 Decline**).
4. Review the **User directory** and use **Manage an existing user** to change a
   persona, suspend a leaver, or reactivate someone.
5. Open the **Data Access Policy** tabs to see exactly which persona can reach which
   page and perform which action.
"""
    )

    with st.expander("Confirm users & assign personas", expanded=False):
        st.markdown(
            """
- New sign-ups arrive as **pending**. Each shows the persona they *requested* - treat
  it as a request, not an entitlement.
- Assign the **least-privilege** persona: **Compliance Lead** (drives the workflow and
  makes decisions), **Control Owner** (delivers remediation), or **IT Owner** (manages
  access). The **Super User** break-glass identity is deliberately not assignable here.
- **Confirm** grants access immediately; **Decline** suspends the sign-up. Both are
  written to the audit trail with your identity.
"""
        )

    with st.expander("Maintain the Data Access Policy"):
        st.markdown(
            """
- The **Page access** matrix shows which persona can open each page (blank = hidden
  from navigation entirely, not just disabled).
- The **Capabilities** matrix shows which persona may perform each action (blank =
  the option is hidden *and* the backend rejects it).
- The policy is the single source of truth in `src/access.py`; it is enforced in three
  layers - navigation, in-page options and backend actions - so access cannot be
  regained by guessing a URL.
"""
        )

# ---- Super User ------------------------------------------------------------------------
with tab_super:
    st.subheader("Super User")
    st.markdown(
        "The **Super User** is a break-glass administrator with **unrestricted access**: "
        "every page and every option, across both the compliance workflow and user "
        "administration. It exists for setup, demos and emergency access - in production "
        "it maps to a privileged, closely-audited admin identity, not a day-to-day login."
    )
    st.info(
        "Because the Super User can do everything the Compliance Lead, Control Owner and "
        "IT Owner can, use one of those personas for normal work and reserve the Super "
        "User for administration. Every Super User action is still recorded in the audit "
        "trail under its own identity."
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

# ---- Team manager ----------------------------------------------------------------------
with tab_mgr:
    st.subheader("Team manager")
    st.markdown(
        "The **Team manager** page (Oversight section) is the supervisory workspace for "
        "the line manager who runs a compliance team. It is read-only - an oversight lens, "
        "not a place to edit records - and everything on it is scoped by the **Team** "
        "selector at the top (All teams, Clearing Compliance, Markets Compliance, Central "
        "Compliance)."
    )

    st.success(
        """
**Your first 10 minutes**
1. Open **Team manager** under *Oversight* and pick your team from the **Team** selector.
2. Read the **verdict** banner and the *at a glance* KPIs - is anything overdue or blocked?
3. Scan the **team roster & workload** table to see who is carrying what.
4. Run a **quality-assurance sample**: set a sample size and click *🎲 Draw new sample*,
   then review the flagged items.
5. Work the **Needs your attention** tabs - overdue, blocked, and decisions pending.
"""
    )

    with st.expander("Team roster & workload", expanded=False):
        st.markdown(
            """
- Everyone in scope is listed with their role(s) - **department head**, **control owner**
  and/or **task owner** - and their live load: open, in progress, blocked, overdue and
  completed counts.
- The table is sorted worst-first (overdue, then blocked, then open load), so the person
  who needs attention is at the top.
- The *Open workload by owner and status* chart shows how open work is distributed across
  the team.
"""
        )

    with st.expander("Quality-assurance sample - supervisory review of completed work"):
        st.markdown(
            """
- Pulls a **random sample** of the team's **completed and waived** tasks so you can
  independently vouch that closed work is actually up to standard.
- Use the **Sample size** slider to set how many items to review, and **🎲 Draw new
  sample** to pull a fresh independent selection (the sample is stable across reruns until
  you redraw it).
- Each item is automatically flagged:
  - 🔴 **QA concern** - a task marked *done* with **no evidence** recorded, or *waived*
    with **no reason** recorded.
  - 🟢 **evidenced** - closure is supported by evidence (or a documented waive reason).
- A summary line tells you how many sampled items raised a concern. Click **Open →** on any
  item to inspect the underlying change.
"""
        )

    with st.expander("Needs your attention & throughput"):
        st.markdown(
            """
- Three tabs surface what needs the manager today: **Overdue** open tasks, **Blocked**
  tasks, and **Decisions pending** (recommendations still awaiting review on the team's
  changes).
- The **Throughput & status mix** expander shows done vs waived vs still-open counts and a
  status breakdown for the selected team.
- This page is read-only: to actually move a task or accept/reject a recommendation, click
  **Open →** to jump to the change (decision controls there still require the Compliance
  Lead role).
"""
        )

# ---- Internal auditor ------------------------------------------------------------------
with tab_audit:
    st.subheader("Internal auditor")
    st.markdown(
        "The **Internal audit** page (Oversight section) is an independent, **strictly "
        "read-only** third-line assurance view. The auditor does not operate the process; "
        "they test whether it is operating as designed and evidenced. Nothing on this page "
        "mutates a record."
    )

    st.success(
        """
**Your first 10 minutes**
1. Open **Internal audit** under *Oversight* and read the **verdict** and *Audit scope* KPIs.
2. Work the **Findings register** - each row is an automated exception test over the whole
   population; expand any row with hits to drill into the offending records.
3. Run **sample-based testing**: set a sample size, *🎲 Draw new sample*, and vouch each
   sampled change end to end.
4. Use the **Audit trail** filters to reconstruct decisions and test segregation of duties.
"""
    )

    with st.expander("Findings register - population-wide exception testing", expanded=False):
        st.markdown(
            """
Automated tests run across every record and each returns **PASS** or **EXCEPTION**:

| Severity | Finding |
| --- | --- |
| 🔴 high | Changes progressed beyond *new* with **no impact assessment** on file |
| 🔴 high | A change marked **closed while gaps/tasks are still open** (gating-integrity breach) |
| 🟠 medium | **Open gaps with no remediation** in flight (no recommendation and no task) |
| 🟠 medium | Tasks closed **done without evidence** |
| 🟠 medium | Tasks **waived without a reason** |
| 🟡 low | Recommendations **rejected without a reason** |
| 🟡 low | **AI assessments never human-reviewed** (Tier 2 / fixture, `human_edited` false) |

Expand any finding with exceptions to list the affected records and jump to each change.
"""
        )

    with st.expander("Sample-based testing - vouch changes end to end"):
        st.markdown(
            """
- Draws an **independent random sample** of changes (adjustable size, redrawable with
  *🎲 Draw new sample*).
- For each sampled change it shows whether it was **assessed**, how many **gaps** and
  **tasks** it has (and how many tasks are closed), the count of **audit events**, and a
  **pass / exception** result covering: no assessment, closure not fully evidenced, and
  closed-with-open-items.
- Click a change to open its full working papers (Source, Assessment, Gaps, Tasks and Audit
  trail tabs).
"""
        )

    with st.expander("Audit trail & segregation of duties"):
        st.markdown(
            """
- The complete **append-only log** of who did what, when, filterable by **actor**, **entity
  type** and a free-text **action / detail** search.
- The **Segregation of duties** expander summarises the distinct actions performed by each
  actor - useful for testing that no single actor performed incompatible steps.
- Because the whole page is read-only, it is safe to hand to an auditor without risk of
  changing state.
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
| **Team manager** | A team's roster and per-person workload, a random quality-assurance sample of completed work, and an attention list (overdue / blocked / decisions), scoped by team | Compliance Team Manager |
| **Internal audit** | Read-only assurance: population-wide exception testing, random sample-based vouching of changes, and the full audit trail with a segregation-of-duties view | Internal Auditor |

**Reference & settings**

| Page | What it's for | Used mostly by |
| --- | --- | --- |
| **Controls library** | Browse and edit internal controls (name, description, owner, keywords) and departments | Compliance Lead, Control Owner |
| **Regulatory feeds** | Regulator/exchange feed management (FCA, CFTC, NFA, LME, CME, ICE), poll now, demo fixtures, database reset | Compliance Lead |

**Administration**

| Page | What it's for | Used mostly by |
| --- | --- | --- |
| **User & access management** | Confirm users, assign personas, and maintain the Data Access Policy (page + capability matrices) | IT Owner, Super User |

**Help**

| Page | What it's for | Used mostly by |
| --- | --- | --- |
| **User guide** | This page | Everyone |
| **How it's built** | Architecture, AI pipeline, cost model, productionisation notes | Technical audiences |
"""
    )

with st.expander("🔐 Who can do what - the Data Access Policy at a glance"):
    st.markdown(
        """
Access is governed by a **Data Access Policy** (data minimisation): each persona is
granted only the pages and options its job needs. Blank = hidden and enforced, not
merely disabled. The IT Owner can view and maintain the live version of these matrices
on the **User & access management** page.

**Which pages each persona can open**

| Page | Compliance Lead | Control Owner | IT Owner | Super User |
| --- | :-: | :-: | :-: | :-: |
| Triage inbox | ✅ | | | ✅ |
| Work on a change | ✅ | ✅ | | ✅ |
| Review gaps | ✅ | ✅ | | ✅ |
| Track remediation | ✅ | ✅ | | ✅ |
| Compliance dashboard | ✅ | | | ✅ |
| Team manager | ✅ | | | ✅ |
| Internal audit | ✅ | | | ✅ |
| Controls library | ✅ | ✅ | | ✅ |
| Regulatory feeds | ✅ | | | ✅ |
| User & access management | | | ✅ | ✅ |
| User guide / How it's built | ✅ | ✅ | ✅ | ✅ |

**Which actions each persona may perform**

| Action | Compliance Lead | Control Owner | IT Owner | Super User |
| --- | :-: | :-: | :-: | :-: |
| Move a change through the lifecycle | ✅ | | | ✅ |
| Confirm / reject linked controls | ✅ | 👁 view only | | ✅ |
| Confirm / reject department routing | ✅ | 👁 view only | | ✅ |
| Accept / edit / reject recommendations | ✅ | 👁 view only | | ✅ |
| Run Tier 1 / Tier 2 assessment | ✅ | ✅ | | ✅ |
| Change a task's status | ✅ | ✅ | | ✅ |
| Waive a task (reason mandatory) | ✅ | ❌ (enforced) | | ✅ |
| Add an ad-hoc task | ✅ | ✅ | | ✅ |
| Edit the controls library | ✅ | ✅ | | ✅ |
| Poll sources / reset the database | ✅ | | | ✅ |
| Confirm users & assign roles | | | ✅ | ✅ |

Personas here are a demo stand-in for authenticated identities (chosen with the sidebar
*Signed in as* selector), not real authentication - the selected persona is recorded as
the actor on every audit event, and the policy is enforced in navigation, in-page
options and the backend.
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
Your *Signed in as* persona in the sidebar is **Control Owner**. Switch to
**Compliance Lead** - decision controls only render for that role.

**"Cannot move to In Progress - N recommendation(s) still awaiting review."**
That's the review gate. Open the *Gaps & recommendations* tab and accept, edit or
reject every recommendation still marked `proposed`.

**"Cannot move to Closed - N task(s) still open."**
That's the completion gate. Every task on the change must be `done` or `waived`
(waiving needs a reason). Check the *Tasks* tab or the Remediation Board.

**Tier 2 says "fixture fallback - no API key".**
No LLM key is configured, so Tier 2 returns curated fixture assessments instead of
live LLM output. The workflow behaves identically; results are canned.

**A change I expected isn't in the Inbox.**
Feeds auto-poll at most every 30 minutes - use **🔄 Poll sources now** on the
Sources page to force a fetch. Re-polls never duplicate items (content-hash dedupe).
If it's still missing, add it with **➕ Add change manually** on the Inbox.

**I marked a change Not Applicable by mistake.**
Not Applicable isn't final: open the change and move it back to *New* (Compliance Lead).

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
