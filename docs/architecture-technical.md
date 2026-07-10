# Technical architecture

The Regulatory Change Tracker is a single Python Streamlit application deployed on
Streamlit Community Cloud from a GitHub repository. All state lives in a DuckDB file
that is re-seeded from fixtures on every cold start.

## Component view

```mermaid
flowchart LR
  subgraph external [External]
    FCA[FCA RSS feeds and pages]
    LLM[OpenAI-compatible LLM API]
    GH[GitHub repo]
  end

  subgraph scc [Streamlit Community Cloud]
    subgraph app [Streamlit app]
      Pages[Multi-page UI - inbox, detail, controls, gaps, board, sources]
      Ingest[ingestion.py - httpx + feedparser, content-hash dedupe]
      Match[matching.py - Model2Vec potion-base-8M + rule tagger]
      Assess[assessment.py - Pydantic AI agent, schema-validated output]
      Route[alignment.py - department routing, gaps, recommendations]
      Flow[workflow.py - lifecycle, tasks, audit]
      Repo[db.py - DuckDB repository and seeding]
    end
    Duck[(DuckDB file - FLOAT ARRAY embeddings)]
    Secrets[st.secrets - optional OPENAI_API_KEY]
  end

  FCA --> Ingest
  GH -->|auto deploy on push| scc
  Pages --> Ingest & Match & Assess & Route & Flow
  Ingest & Match & Assess & Route & Flow --> Repo --> Duck
  Assess -->|gated calls| LLM
  Secrets --> Assess
```

## Key technical decisions

| Concern | Choice | Rationale |
| --- | --- | --- |
| Runtime | Streamlit multi-page app | Single deployable unit; Community Cloud free hosting |
| Storage | DuckDB file, re-seeded on cold start | Ephemeral cloud storage becomes a feature: resettable demo |
| Vector search | DuckDB native `FLOAT[256]` arrays + `array_cosine_distance` | DB-native ranking, no extra service; `vss` HNSW extension is the scale-up path |
| Tier 1 embeddings | Model2Vec `minishlab/potion-base-8M` (static, ~30 MB, CPU-only) | Semantic matching at zero API cost inside the ~1 GB memory tier |
| Tier 2 LLM | Pydantic AI agent with `AssessmentResult` output schema | Validated structured output with automatic retry; model-agnostic |
| Cost control | Tier 1 threshold gates Tier 2; token usage logged in `ai_usage` | LLM only runs when semantically justified; spend is visible |
| Dependencies | `uv` (`pyproject.toml` + `uv.lock`, `package = false`) | Community Cloud resolves `uv.lock` natively |
| Fallback | Canned fixture assessments | Demo works with no API key and no network |

## Tiered AI pipeline

```mermaid
sequenceDiagram
  participant U as User
  participant T1 as Tier 1 matcher
  participant DB as DuckDB
  participant T2 as Tier 2 agent
  participant L as LLM API

  U->>T1: new change detected / scored
  T1->>DB: embed change (Model2Vec), store FLOAT[256]
  T1->>DB: rank controls by array_cosine_distance + rule boosts
  T1-->>U: candidates, applicability score, heuristic severity
  alt score >= threshold or user request
    U->>T2: run Tier 2
    alt API key configured
      T2->>L: prompt with top-N candidates only
      L-->>T2: schema-validated AssessmentResult (retry on invalid)
      T2->>DB: log token usage
    else no API key
      T2->>DB: load canned fixture assessment
    end
    T2->>DB: persist summary, links, departments, gaps, recommendations
  else below threshold
    T1->>DB: mark low priority, never call LLM
  end
```

## Deployment topology

```mermaid
flowchart LR
  Dev[Developer] -->|git push| Repo[GitHub main branch]
  Repo -->|auto redeploy| SCC[Streamlit Community Cloud]
  SCC -->|cold start| Seed[db.py seed from data/fixtures]
  User[Browser] --> SCC
  Admin[App owner] -->|set OPENAI_API_KEY| Secrets[App secrets]
  Secrets --> SCC
```
