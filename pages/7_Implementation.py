"""Implementation deep-dive: architecture, models, design decisions and live internals."""

import os
import re

import pandas as pd
import streamlit as st

from src import assessment, db, matching
from src.app_common import bootstrap, sidebar

bootstrap()
actor = sidebar()

st.title("🧱 How it's built")
st.caption(
    "How this system is built and why: models, data flow, cost controls, trade-offs "
    "and what production hardening would look like. Everything on this page reads "
    "live from the running system."
)

tab_arch, tab_models, tab_play, tab_data, tab_cost, tab_decisions, tab_prod = st.tabs(
    [
        "🗺️ Architecture",
        "🤖 AI models",
        "🧪 Matching playground",
        "🗄️ Data model",
        "💷 Cost & telemetry",
        "⚖️ Design decisions",
        "🚀 Productionisation",
    ]
)

# ---- Architecture ----------------------------------------------------------------
with tab_arch:
    st.subheader("System architecture")
    st.graphviz_chart(
        """
digraph G {
    rankdir=LR;
    node [shape=box, style="rounded,filled", fillcolor="#eef3fb", fontname="Helvetica", fontsize=11];
    edge [fontname="Helvetica", fontsize=9];

    subgraph cluster_ingest {
        label="Ingestion (UK + US venues)"; style=rounded; color="#b8c8e0";
        rss [label="RSS feeds\\n(FCA, CFTC, NFA)"];
        jsonapi [label="JSON listing APIs\\n(Federal Register, LME, CME, ICE)"];
        page [label="Page monitors"];
        manual [label="Manual entry"];
    }
    dedupe [label="SHA-256 content-hash\\ndedupe"];
    changes [label="changes\\n(DuckDB)", fillcolor="#fdf2d0"];

    tier1 [label="Tier 1 matcher\\nModel2Vec potion-base-8M\\ncosine in SQL + rule boosts\\n(free, every change)"];
    gate [label="Gate:\\nscore >= 0.45?", shape=diamond, fillcolor="#f8e0e0"];
    tier2 [label="Tier 2 assessment\\nPydantic AI, schema-validated\\n(LLM, on demand)"];
    fixture [label="Fixture fallback\\n(no API key needed)"];

    outputs [label="gaps + required changes\\n+ recommendations\\n+ department routing", fillcolor="#fdf2d0"];
    review [label="Compliance Lead\\nreview (accept / edit / reject)"];
    tasks [label="Pre-assigned\\nremediation tasks", fillcolor="#fdf2d0"];
    audit [label="Audit trail +\\nnotifications", fillcolor="#e8f5e9"];

    rss -> dedupe; jsonapi -> dedupe; page -> dedupe; manual -> dedupe;
    dedupe -> changes -> tier1 -> gate;
    gate -> tier2 [label="yes / user asks"];
    tier2 -> fixture [label="no API key", style=dashed];
    tier2 -> outputs; fixture -> outputs;
    outputs -> review -> tasks;
    review -> audit [style=dashed]; tasks -> audit [style=dashed];
}
"""
    )
    st.markdown(
        """
**Deployment shape.** A single Streamlit process is the whole system: UI, business
logic and database. DuckDB runs in-process (no server), the embedding model runs
on CPU in the same process, and the only external dependency is the optional LLM
API. That makes the unit of deployment one container / one Community Cloud app,
with the database rebuilt from fixtures on cold start (ephemerality is a feature
for a demo, a limitation for production - see the Productionisation tab).

**Key flows.**
1. **Ingest** - RSS feeds, JSON listing APIs and page monitors across UK and US
   venues (FCA, CFTC, NFA, LME, CME, ICE), plus manual entries, are hashed
   (SHA-256 of title + summary + body text + URL) so re-polling never duplicates
   a change.
2. **Tier 1 (free)** - every change is embedded once and ranked against the
   control library *inside SQL* using `array_cosine_distance` on `FLOAT[256]`
   columns; regex rule tags add domain boosts (capped at +0.3).
3. **Tier 2 (paid, gated)** - only called above the relevance threshold or on
   user request. Output is a Pydantic schema, so a malformed LLM response is
   retried, never persisted.
4. **Human-in-the-loop** - nothing becomes a task without a Compliance Lead
   decision, and lifecycle gates block progression while reviews are pending.
"""
    )

# ---- AI models --------------------------------------------------------------------
with tab_models:
    st.subheader("Models in use")
    active_model = os.environ.get("RCT_MODEL", assessment.DEFAULT_MODEL)
    llm_on = assessment.llm_available()
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Tier": "Tier 1 - semantic matching",
                    "Model": matching.MODEL_NAME,
                    "Type": "Static embeddings (Model2Vec)",
                    "Where it runs": "In-process, CPU only (~30 MB)",
                    "Output": f"FLOAT[{db.EMBED_DIM}] vectors, cosine-ranked in DuckDB",
                    "Cost": "Zero per call",
                    "Runs": "On every change, and at seed time for controls/departments",
                },
                {
                    "Tier": "Tier 2 - impact assessment",
                    "Model": active_model,
                    "Type": "LLM via Pydantic AI (OpenAI-compatible)",
                    "Where it runs": "External API",
                    "Output": "Schema-validated AssessmentResult (retries=2 on invalid output)",
                    "Cost": "Per-token, metered in ai_usage",
                    "Runs": f"Only above Tier 1 score {matching.TIER2_THRESHOLD} or on demand",
                },
            ]
        ),
        width="stretch",
        hide_index=True,
    )
    st.markdown(
        f"""
- **Live LLM status:** {"🟢 API key configured - Tier 2 calls the model above" if llm_on
        else "🔴 no API key - Tier 2 falls back to curated fixture assessments (demo still works end-to-end)"}
- **Model override:** set the `RCT_MODEL` environment variable (any Pydantic AI model string).
- **Key resolution:** `OPENAI_API_KEY` env var, falling back to Streamlit secrets.
- **Offline telemetry:** fixture assessments replay the representative token counts
  captured when they were generated into `ai_usage`, so the cost dashboard stays
  populated without a live key (the `generic` fallback reports zero spend).

**Why a static embedding model for Tier 1?** Model2Vec distils a sentence
transformer into a static token-vector lookup: no attention pass, no GPU, ~30 MB
on disk, inference in microseconds. Accuracy is lower than a full transformer,
but Tier 1 only needs to *rank candidates and gate spend* - the LLM does the
nuanced reading. That trade (recall over precision, then verify with a stronger
model) is the core cost-control pattern of the system.

**Why schema-validated LLM output?** The Tier 2 response is parsed straight into
Pydantic models ({', '.join(m.__name__ for m in (assessment.AssessmentResult, assessment.Gap, assessment.RequiredChange))}).
If the model returns anything malformed, Pydantic AI retries with the validation
error fed back - the database never sees free-text sludge, and downstream code
never defends against missing fields.
"""
    )

    st.subheader("Tier 1 rule boosts (domain heuristics)")
    st.caption(
        "Regex tags typical of UK FCA supervision of a commodities broker/clearer. "
        "A tag fires on the change text; controls whose keywords match the same tag get the boost."
    )
    st.dataframe(
        pd.DataFrame(
            [
                {"Tag": tag, "Boost": f"+{boost:.2f}", "Pattern": pattern}
                for pattern, (boost, tag) in matching.RULE_TAGS.items()
            ]
        ),
        width="stretch",
        hide_index=True,
    )

# ---- Matching playground ------------------------------------------------------------
with tab_play:
    st.subheader("Try the Tier 1 matcher live")
    st.caption(
        "Paste any regulatory text. It is embedded in-process and ranked against the "
        "seeded control library exactly as the ingestion pipeline would do it - no LLM involved."
    )
    sample = (
        "Firms must ensure client money is segregated in designated client bank accounts, "
        "with daily internal reconciliations and prompt resolution of discrepancies."
    )
    text = st.text_area("Regulatory text", value=sample, height=120)
    if st.button("▶ Score against control library", type="primary", disabled=not text.strip()):
        emb = matching.embed([text])[0]
        tags = matching.rule_tags(text)
        rows = db.q(
            f"""
            SELECT c.code, c.name, c.keywords, d.name AS department,
                   1 - array_cosine_distance(c.embedding, CAST(? AS FLOAT[{db.EMBED_DIM}])) AS sim
            FROM controls c JOIN departments d ON d.id = c.department_id
            ORDER BY sim DESC LIMIT 8
            """,
            [emb],
        )
        tag_names = {t for t, _ in tags}
        st.markdown(
            "**Rule tags fired:** "
            + (" ".join(f"`{t}` (+{b:.2f})" for t, b in tags) if tags else "_none_")
        )
        scored = []
        for r in rows:
            boost = 0.0
            for pattern, (b, tag) in matching.RULE_TAGS.items():
                if tag in tag_names and re.search(pattern, r["keywords"], flags=re.IGNORECASE):
                    boost += b
            boost = min(boost, 0.3)
            scored.append(
                {
                    "Control": f"{r['code']} - {r['name']}",
                    "Department": r["department"],
                    "Semantic": round(float(r["sim"]), 3),
                    "Rule boost": round(boost, 2),
                    "Combined": round(float(r["sim"]) + boost, 3),
                }
            )
        scored.sort(key=lambda s: s["Combined"], reverse=True)
        st.dataframe(pd.DataFrame(scored), width="stretch", hide_index=True)
        top = scored[0]["Combined"] if scored else 0
        if top >= matching.TIER2_THRESHOLD:
            st.success(
                f"Top combined score {top:.2f} ≥ {matching.TIER2_THRESHOLD} - "
                "this change would be flagged for the Tier 2 LLM assessment."
            )
        else:
            st.info(
                f"Top combined score {top:.2f} < {matching.TIER2_THRESHOLD} - "
                "Tier 2 would not be recommended; no LLM spend."
            )

# ---- Data model ---------------------------------------------------------------------
with tab_data:
    st.subheader("Live schema explorer")
    st.caption("Read directly from DuckDB's information_schema, with live row counts.")
    tables = db.q(
        """SELECT table_name FROM information_schema.tables
           WHERE table_schema = 'main' ORDER BY table_name"""
    )
    counts = {
        t["table_name"]: db.q(f'SELECT count(*) AS n FROM "{t["table_name"]}"')[0]["n"]
        for t in tables
    }
    overview_cols = st.columns(4)
    for i, (name, n) in enumerate(counts.items()):
        overview_cols[i % 4].metric(name, n)

    picked = st.selectbox("Inspect table", list(counts))
    cols = db.q(
        """SELECT column_name, data_type, is_nullable FROM information_schema.columns
           WHERE table_schema = 'main' AND table_name = ? ORDER BY ordinal_position""",
        [picked],
    )
    st.dataframe(pd.DataFrame(cols), width="stretch", hide_index=True)
    if st.toggle("Show sample rows (embeddings hidden)", key="sample_rows"):
        sample_cols = ", ".join(
            f'"{c["column_name"]}"' for c in cols if c["data_type"] != f"FLOAT[{db.EMBED_DIM}]"
        )
        st.dataframe(
            pd.DataFrame(db.q(f'SELECT {sample_cols} FROM "{picked}" LIMIT 10')),
            width="stretch",
            hide_index=True,
        )

    st.markdown(
        f"""
**Notable modelling choices.**
- **Embeddings live in the database** as `FLOAT[{db.EMBED_DIM}]` columns and are ranked
  with `array_cosine_distance` in SQL - no separate vector store, no sync problem.
- **Everything is traceable end-to-end:** a task links to its recommendation, which
  links to its gap, which links to the regulatory change - and `required_changes`
  records what the regulation forces, with rule references and deadlines.
- **`audit_events` is append-only** and written by every state-changing function,
  which is what makes the "fully audited compliant state" claim honest.
- **Idempotent seeding + `CREATE TABLE IF NOT EXISTS`** means schema additions
  (like `required_changes`) apply to existing databases with no migration step -
  acceptable for a PoC, replaced by real migrations in production.
"""
    )

# ---- Cost & telemetry -----------------------------------------------------------------
with tab_cost:
    st.subheader("AI spend telemetry")
    usage = db.q("SELECT * FROM ai_usage ORDER BY ts DESC")
    total_tokens = sum(u["prompt_tokens"] + u["completion_tokens"] for u in usage)
    kcols = st.columns(3)
    kcols[0].metric("LLM calls", len(usage))
    kcols[1].metric("Total tokens", f"{total_tokens:,}")
    kcols[2].metric("Tier 1 runs (free)", db.q(
        "SELECT count(*) AS n FROM assessments WHERE tier = 'tier1'")[0]["n"])
    if usage:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "When": u["ts"],
                        "Model": u["model"],
                        "Purpose": u["purpose"],
                        "Prompt tokens": u["prompt_tokens"],
                        "Completion tokens": u["completion_tokens"],
                    }
                    for u in usage
                ]
            ),
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("No LLM calls recorded yet - Tier 1 and the fixture fallback are free.")
    st.markdown(
        f"""
**The cost model in one sentence:** the expensive model is only invoked when the
free model says it is worth it (combined score ≥ {matching.TIER2_THRESHOLD}) or a
human explicitly asks, every call is metered per-token into `ai_usage`, and the
sidebar shows the running spend so cost is visible in the product, not just in a
billing console. Offline fixture assessments replay the representative spend
captured when they were generated, so this telemetry stays meaningful without a
live key.
"""
    )

# ---- Design decisions ------------------------------------------------------------------
with tab_decisions:
    st.subheader("Design decisions and trade-offs")
    st.caption("The questions a technical architect would (and should) ask, answered honestly.")

    with st.expander("Why Streamlit rather than a React SPA + API backend?"):
        st.markdown(
            """
**Decision:** ship the whole PoC as one Streamlit app.

**For:** one deployable unit, zero API surface to design and version, free hosting,
and the audience (compliance stakeholders) evaluates workflows, not front-end polish.
Time-to-first-demo was days, not weeks.

**Against / accepted costs:** no fine-grained access control, server-rendered
interactivity limits (full rerun per interaction), and any production build would
introduce a proper API layer. The `src/` modules are deliberately UI-free so that
layer can be added without rewriting business logic.
"""
        )
    with st.expander("Why DuckDB instead of Postgres + a vector database?"):
        st.markdown(
            """
**Decision:** a single in-process DuckDB file holds relational data *and* vectors.

**For:** no infrastructure, native `FLOAT[N]` arrays with `array_cosine_distance`
ranking in plain SQL, and the entire state is one file that reseeds from fixtures.
At this scale (tens of controls, hundreds of changes) exact brute-force cosine
in SQL beats the operational cost of a dedicated vector store by miles.

**Against / accepted costs:** single-writer concurrency (guarded with a process
lock), no replication, ephemeral on Community Cloud. Production would move to
Postgres + pgvector - same SQL shape, managed durability.
"""
        )
    with st.expander("Why a two-tier AI pipeline instead of calling the LLM on everything?"):
        st.markdown(
            """
**Decision:** free static embeddings triage every change; the LLM only reads
what the triage (or a human) promotes.

**For:** regulatory feeds are high-volume and mostly irrelevant to any one firm.
Embedding-based ranking costs nothing and filters the noise; the LLM's expensive
judgement is reserved for plausible hits. This also bounds worst-case spend:
an RSS flood cannot generate an API bill.

**Against / accepted costs:** Tier 1 can miss subtle relevance a full read would
catch (mitigated by the manual "Run Tier 2" override), and thresholds need
periodic recalibration against confirmed/rejected outcomes - which the audit
data already captures for a future evaluation loop.
"""
        )
    with st.expander("Why schema-validated LLM output (Pydantic AI) instead of prompt-and-parse?"):
        st.markdown(
            """
**Decision:** the LLM must return an `AssessmentResult` that validates against
typed models (controls, departments, gaps, required changes, recommendations).

**For:** invalid output triggers automatic retry with the validation error fed
back; hallucinated control codes are dropped at persist time because links are
resolved against the real control library; and the UI renders typed rows, never
raw model text. In a regulated context, "the AI said something unparseable"
must be an impossible state.

**Against / accepted costs:** rigid schemas constrain the model's expressiveness
and schema evolution needs care (defaults keep old fixtures valid - exactly how
`required_changes` was added without breaking anything).
"""
        )
    with st.expander("Why human-in-the-loop gates instead of full automation?"):
        st.markdown(
            """
**Decision:** AI proposes; a Compliance Lead disposes. Lifecycle transitions are
blocked while recommendations are unreviewed, and only accepted recommendations
become tasks.

**For:** accountability is non-negotiable in compliance - a named person accepts
each remediation, and the audit trail records who did what and when. It also
generates labelled data (accepted vs rejected) for future model evaluation.

**Against / accepted costs:** throughput is bounded by reviewer capacity. The
mitigation path is confidence-based auto-triage of the obviously-irrelevant,
never auto-acceptance of remediation.
"""
        )
    with st.expander("How does the system behave when the LLM is down or unfunded?"):
        st.markdown(
            """
Degradation is graceful by design: without an API key (or if the call fails),
Tier 2 falls back to curated fixture assessments so every workflow remains
demonstrable end-to-end. Tier 1, ingestion, routing, task management and audit
have zero external dependencies. The demo cannot be bricked by a missing secret.
"""
        )
    with st.expander("What about security and access control?"):
        st.markdown(
            """
A **Data Access Policy** (data minimisation) is the single source of truth in
`src/access.py`: it maps four personas - **Compliance Lead**, **Control Owner**,
**IT Owner** and **Super User** - to the pages and capabilities each may use, and
is enforced in three layers:

1. **Navigation** - `build_navigation()` registers only a persona's permitted
   pages, so out-of-policy pages are unreachable (not merely hidden), even by
   direct navigation.
2. **In-page options** - pages call `access.can(role, capability)` to show or hide
   controls, so a Control Owner never sees the Compliance Lead's decision buttons
   and vice versa.
3. **Backend** - `workflow`/`alignment` re-check the same capabilities before
   mutating state, so gating is defence-in-depth rather than cosmetic.

The **IT Owner** confirms users and assigns least-privilege personas (a stand-in
for identity provisioning); the **Super User** is a break-glass admin. Honest
scope: personas are still a demo stand-in for authenticated identity - there is no
real authentication yet. Secrets follow Streamlit's standard resolution (env var,
then secrets store) and never touch the repo. Production hardening (Productionisation
tab): SSO/OIDC feeding the persona/role, the same policy enforced server-side as
RBAC, an encrypted-at-rest managed database, and per-user audit identity.
"""
        )
    with st.expander("How would this scale 100x?"):
        st.markdown(
            """
The bottlenecks arrive in this order:
1. **Database** - single-file DuckDB → Postgres + pgvector (same query shapes).
2. **Polling** - on-demand/30-min-throttled polls → scheduled workers (APScheduler,
   Celery beat, or platform cron) writing through the same ingestion functions.
3. **UI process** - Streamlit rerun model → API + SPA once concurrent editing
   and fine-grained permissions matter.
4. **Embeddings** - still fine: static-model inference is microseconds per text;
   at millions of controls you'd add an ANN index (pgvector HNSW) rather than
   a bigger model.

Deliberately *not* a bottleneck: the LLM, because Tier 1 gating means Tier 2
volume grows with *relevant* changes, not with feed volume.
"""
        )

# ---- Productionisation --------------------------------------------------------------
with tab_prod:
    st.subheader("From PoC to production")
    st.dataframe(
        pd.DataFrame(
            [
                {"Area": "Identity & access", "PoC today": "Sidebar role switcher, no auth",
                 "Production": "SSO/OIDC, server-side RBAC, per-user audit identity"},
                {"Area": "Database", "PoC today": "In-process DuckDB, reseeded on cold start",
                 "Production": "Managed Postgres + pgvector, real migrations, backups"},
                {"Area": "Ingestion", "PoC today": "Poll-on-demand + 30-min throttle",
                 "Production": "Scheduled workers, more sources (PRA, ESMA, HMT), webhook/e-mail intake"},
                {"Area": "Regulation versioning", "PoC today": "Flat change records, hash dedupe",
                 "Production": "Link updates to prior versions, diff old vs new text into the Tier 2 prompt"},
                {"Area": "Control baselines", "PoC today": "LLM assumes current state",
                 "Production": "Read real control/procedure records so gaps compare against evidence, not assumption"},
                {"Area": "Model quality", "PoC today": "Manual threshold, no evals",
                 "Production": "Evaluation loop from accept/reject labels, threshold calibration, prompt regression tests"},
                {"Area": "Observability", "PoC today": "ai_usage table + sidebar counter",
                 "Production": "Structured logging, tracing on LLM calls, alerting on ingestion failures"},
                {"Area": "Compliance of the tool itself", "PoC today": "Append-only audit table",
                 "Production": "Immutable audit store, retention policy, SM&CR-aligned approval records"},
            ]
        ),
        width="stretch",
        hide_index=True,
    )
    st.markdown(
        """
**Sequencing rationale:** identity and database durability come first because they
are trust prerequisites; regulation versioning and control baselines come next
because they raise *answer quality* (the gap analysis stops assuming and starts
comparing); the evaluation loop lands last but is seeded from day one, because
every accept/reject decision the app records today is tomorrow's labelled dataset.
"""
    )
