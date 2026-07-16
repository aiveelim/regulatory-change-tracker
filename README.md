# Regulatory Change Tracker (PoC)

An automated regulatory change tracker for a financial platform modelled on a global
commodities broker/clearer with FCA and CFTC/NFA oversight and LME/CME/ICE exchange
memberships. It detects regulatory changes across UK and US regulators and the
exchange notice boards (rule filings and disciplinary notices), assesses their impact
against an internal control library, routes them to the responsible department and
compliance team, identifies gaps with recommended process/workflow/tooling updates,
and tracks remediation through to a fully audited `compliant` state.

**Stack highlights (a "what's possible" prototype):**

- **Streamlit** multi-page app - single deployable unit, free hosting on Community Cloud
- **DuckDB** with native vector search - embeddings live in `FLOAT[256]` columns, ranked in SQL with `array_cosine_distance`
- **Model2Vec** static embeddings (`potion-base-8M`, ~30 MB, CPU-only) - semantic control matching at zero API cost
- **Pydantic AI** - schema-validated LLM assessments with automatic retry, gated behind the free Tier 1 matcher for cost control
- **uv** dependency management (`uv.lock` is resolved natively by Streamlit Community Cloud)
- **OKF v0.1 knowledge catalogue** - the domain knowledge ships as an [Open Knowledge Format](docs/knowledge/index.md) bundle

## How it works

```
FCA · CFTC · NFA        ──> ingest + dedupe ──> Tier 1 semantic scoring (free)
LME · CME · ICE sources
                                         │  above threshold
                                         ▼
                             Tier 2 LLM assessment (Pydantic AI)
                                         │
                     departments + gaps + recommendations
                                         │  Compliance Lead accepts
                                         ▼
                    pre-assigned remediation tasks ──> compliant ✔
```

Full diagrams: [technical architecture](docs/architecture-technical.md) ·
[functional architecture](docs/architecture-functional.md) ·
[process workflows](docs/process-workflows.md)

## Run locally

Requires [uv](https://docs.astral.sh/uv/) (Python 3.11+ is fetched automatically).

```bash
uv sync
uv run streamlit run streamlit_app.py
```

The app seeds itself on first run: 11 financial-firm-style departments, 31 controls mapped to
FCA sourcebooks and US/exchange rulebooks, 15 sources (FCA feeds plus CFTC, NFA, LME, CME and
ICE rule filings and disciplinary notices) and 8 curated demo changes spanning both
jurisdictions (e.g. a CASS policy statement, a CFTC margin rule, an LME disciplinary notice,
a CME Rule 575 advisory).

### Optional: enable the live LLM (Tier 2)

Create `.streamlit/secrets.toml`:

```toml
OPENAI_API_KEY = "sk-..."
```

Without a key, Tier 2 falls back to curated fixture assessments - the full demo path
still works offline.

## Demo script (5 minutes)

1. **Triage inbox** - three seeded FCA changes with Tier 1 relevance scores. Open *PS26/4 (CASS)*.
2. **Assessment tab** - run Tier 2. The assessment links CASS controls (CL-01, AE-05, CL-02)
   with rationale and severity.
3. **Departments tab** - route: the change lands on Treasury & Client Assets and Clearing,
   with Clearing Compliance responsible. Confirm the routing (a notification fires).
4. **Gaps tab** - three categorized gaps (process/workflow/tooling) with recommendations.
   Accept them: tasks are auto-created, pre-assigned to the department heads.
5. **Move the change** through `triaged → assessing → aligning → remediating` from the
   header buttons (gates enforce recommendation review first).
6. **Remediation board** - progress the tasks to done.
7. Back on the change: **move to `compliant`** and show the full audit trail.
8. **Gap register** - firm-wide gaps filterable by department/category/severity.
9. Sidebar shows LLM calls and token spend - Tier 1 gating keeps it near zero.

## Deploy to Streamlit Community Cloud

1. Push this repo to GitHub (public repo for the free tier).
2. Go to [share.streamlit.io](https://share.streamlit.io), click **Create app**, pick the
   repo, branch `main`, entry point `streamlit_app.py`.
3. Under **Advanced settings**, choose Python 3.13 and (optionally) add
   `OPENAI_API_KEY = "sk-..."` to the app secrets.
4. Deploy. Dependencies install from `uv.lock` automatically; pushes to `main` redeploy.

Storage on Community Cloud is ephemeral - the app re-seeds DuckDB from
`data/fixtures/` on every cold start, so the hosted demo is always clean.

## Project layout

```
streamlit_app.py        entry point: st.navigation router (Change workflow / Oversight / Reference & settings / Help)
pages/                  inbox, change detail, controls, gap register, board, sources, dashboards, team manager, internal audit, user guide, implementation
src/
  db.py                 DuckDB schema + repository + seeding
  ingestion.py          RSS/JSON-API/page polling (FCA, CFTC, NFA, LME, CME, ICE), content-hash dedupe
  matching.py           Tier 1: Model2Vec + DuckDB cosine ranking + rule boosts
  assessment.py         Tier 2: Pydantic AI agent + fixture fallback
  alignment.py          department routing, gaps, recommendation lifecycle
  workflow.py           lifecycle transitions, tasks, audit, compliant gating
data/fixtures/          departments, controls, sources, demo changes, canned assessments
docs/
  architecture-*.md     technical + functional architecture (Mermaid)
  process-workflows.md  lifecycle, swimlane, gap-to-task flows (Mermaid)
  knowledge/            OKF v0.1 knowledge bundle (index.md, log.md, concepts)
```

## Scope notes

This is a proof of concept: demo role switcher instead of SSO, poll-on-demand instead of
background schedulers, and fixture fallbacks instead of hard LLM dependencies. Coverage
spans UK FCA, US CFTC/NFA and the LME/CME/ICE exchange notice boards; further
jurisdictions are a matter of adding sources and control tags. Some exchange endpoints
sit behind bot protection (notably CME and LME), so live polls from blocked networks
record an error status and the demo falls back to bundled fixtures. It does not constitute legal
or regulatory advice.
