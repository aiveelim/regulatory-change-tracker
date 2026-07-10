---
type: table
title: ImpactAssessment
description: A tiered assessment run for a change - summary, severity, tier used and token cost, plus scored control links.
resource: duckdb://tracker/assessments
tags: [entity, assessment, ai]
timestamp: 2026-07-10
---

# ImpactAssessment (`assessments` + `assessment_controls`)

One row per assessment run of a [RegulatoryChange](regulatory-change.md), produced by the
[tiered AI pipeline](../systems/tiered-ai-pipeline.md).

## Schema - `assessments`

| Column | Type | Notes |
| --- | --- | --- |
| id | TEXT | primary key |
| change_id | TEXT | assessed change |
| summary | TEXT | impact summary |
| severity | TEXT | low, medium, high, critical |
| tier | TEXT | tier1, tier2 or fixture |
| model_used | TEXT | embedding model, LLM name or fixture-fallback |
| prompt_tokens / completion_tokens | INTEGER | cost visibility |
| human_edited | BOOLEAN | set when edited by a person |

## Schema - `assessment_controls`

| Column | Type | Notes |
| --- | --- | --- |
| assessment_id / change_id / control_id | TEXT | link change to [Control](control.md) |
| tier1_score | DOUBLE | cosine similarity |
| rule_boost | DOUBLE | keyword rule boost |
| combined_score | DOUBLE | ranking score |
| rationale | TEXT | why the control is affected |
| status | TEXT | suggested, confirmed, rejected |
