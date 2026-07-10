---
type: process
title: Impact assessment
description: Tiered assessment of a regulatory change against the internal control library - free semantic matching first, gated LLM second.
tags: [assessment, embeddings, llm, cost-control]
timestamp: 2026-07-10
---

# Impact assessment

Two tiers, described fully in the [tiered AI pipeline](../systems/tiered-ai-pipeline.md):

1. **Tier 1 (always, free)** - Model2Vec static embeddings and DuckDB cosine ranking match
   the change text against every [Control](../entities/control.md); a keyword/regex rule
   tagger boosts scores for UK FCA domain terms (CASS, MAR, SMCR, position limits, etc.).
   Output: candidate control links with scores and a heuristic severity stored on an
   [ImpactAssessment](../entities/impact-assessment.md).
2. **Tier 2 (gated)** - a Pydantic AI agent receives only the top-N candidates and returns a
   schema-validated result: summary, confirmed control links with rationale, severity,
   suggested departments, and [gap items](../entities/gap-item.md) with
   [recommendations](../entities/recommendation.md). Token usage is logged for the
   [LLM token spend metric](../metrics/llm-token-spend.md). Without an API key the system
   falls back to curated fixture assessments.

The Compliance Lead then confirms or rejects each suggested control link; decisions are
audited.
