# Regulatory Change Tracker (PoC)

An automated regulatory change tracker for a UK FCA-regulated financial platform
(modelled on a global commodities broker/clearer). It detects FCA regulatory
changes, assesses their impact against an internal control library, routes them to the
responsible department and compliance team, identifies gaps with recommended
process/workflow/tooling updates, and tracks remediation through to a fully audited
`compliant` state.

**Stack highlights (a "what's possible" prototype):**

- **Streamlit** multi-page app - single deployable unit, free hosting on Community Cloud
- **DuckDB** with native vector search - embeddings live in `FLOAT[256]` columns, ranked in SQL with `array_cosine_distance`
- **Model2Vec** static embeddings (`potion-base-8M`, ~30 MB, CPU-only) - semantic control matching at zero API cost
- **Pydantic AI** - schema-validated LLM assessments with automatic retry, gated behind the free Tier 1 matcher for cost control
- **uv** dependency management (`uv.lock` is resolved natively by Streamlit Community Cloud)
- **OKF v0.1 knowledge catalogue** - the domain knowledge ships as an [Open Knowledge Format](docs/knowledge/index.md) bundle

## How it works

```
FCA sources ──> ingest + dedupe ──> Tier 1 semantic scoring (free)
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

The app seeds itself on first run: 11 financial-firm-style departments, 23 controls mapped to FCA
sourcebooks, 3 FCA sources and 3 curated demo changes (a CASS policy statement, a Market
Watch surveillance letter, an operational resilience consultation).

### Optional: enable the live LLM (Tier 2)

Create `.streamlit/secrets.toml`:

```toml
OPENAI_API_KEY = "sk-..."
```

Without a key, Tier 2 falls back to curated fixture assessments - the full demo path
still works offline.

## Demo script (5 minutes)

1. **Inbox** - three seeded FCA changes with Tier 1 relevance scores. Open *PS26/4 (CASS)*.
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
streamlit_app.py        entry point (Inbox)
pages/                  change detail, controls, gap register, board, sources, dashboards, user guide
src/
  db.py                 DuckDB schema + repository + seeding
  ingestion.py          FCA RSS/page polling, content-hash dedupe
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
background schedulers, fixture fallbacks instead of hard LLM dependencies, and UK FCA
only (EU/US jurisdictions are a matter of adding sources and control tags). It does not
constitute legal or regulatory advice.
