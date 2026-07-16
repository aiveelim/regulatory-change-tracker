---
type: metric
title: LLM token spend
description: Total prompt and completion tokens consumed by Tier 2 assessments, per call and cumulative.
tags: [metric, cost, llm]
timestamp: 2026-07-10
---

# LLM token spend

Every Tier 2 call made by the [tiered AI pipeline](../systems/tiered-ai-pipeline.md) logs
one `ai_usage` row (timestamp, change, model, prompt/completion tokens).

```sql
SELECT model, count(*) AS calls,
       sum(prompt_tokens) AS prompt, sum(completion_tokens) AS completion
FROM ai_usage GROUP BY model;
```

Shown live in the app sidebar. The Tier 1 gate exists precisely to keep this metric low:
changes below the relevance threshold never spend tokens.

When no API key is configured, Tier 2 falls back to the canned fixture bundle
(`data/fixtures/canned_assessments.json`). Those fixtures were generated once from
a live model and carry the real per-change token counts, which the fixture path
replays into `ai_usage` so the offline demo still exercises this metric — no live
calls, representative figures.
