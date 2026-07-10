---
type: system
title: Tiered AI pipeline
description: Two-tier cost-controlled assessment - free Model2Vec semantic matching gates a schema-validated Pydantic AI LLM agent.
tags: [system, ai, embeddings, llm, cost-control]
timestamp: 2026-07-10
---

# Tiered AI pipeline

## Tier 1 - semantic matching (always runs, zero API cost)

`src/matching.py` embeds change text with Model2Vec static embeddings
(`minishlab/potion-base-8M`, ~30 MB, CPU-only) and ranks the
[control library](../entities/control.md) with DuckDB's native
`array_cosine_distance`. A rule-based keyword/regex tagger (client money, CASS, MAR,
SMCR, position limits, ...) boosts scores and yields explainable tags. Output: candidate
control links, an overall applicability score and a heuristic severity.

## Gating

Changes whose top combined score is below the threshold (0.45) are marked low priority
and never invoke the LLM automatically. Users can force a Tier 2 run from the UI.

## Tier 2 - LLM assessment (gated)

`src/assessment.py` runs a Pydantic AI agent whose output schema
(`AssessmentResult`) enforces: summary, severity, control links with rationale,
department suggestions, and gaps with recommendations. Responses are validated against
the schema with automatic retry on malformed output. Only the top-N Tier 1 candidates are
included in the prompt to keep tokens small; per-call token counts land in `ai_usage`
for the [token spend metric](../metrics/llm-token-spend.md).

## Fallback

Without an `OPENAI_API_KEY` in Streamlit secrets, Tier 2 loads curated fixture
assessments keyed to the bundled demo changes, so the hosted demo never breaks.
