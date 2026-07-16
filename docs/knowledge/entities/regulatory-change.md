---
type: table
title: RegulatoryChange
description: A detected or manually entered regulatory update, tracked through the compliance lifecycle.
resource: duckdb://tracker/changes
tags: [entity, changes]
timestamp: 2026-07-10
---

# RegulatoryChange (`changes`)

One row per regulatory update detected by [Multi-source ingestion](../systems/multi-source-ingestion.md) or
entered manually. Deduplicated by content hash.

## Schema

| Column | Type | Notes |
| --- | --- | --- |
| id | TEXT | primary key |
| title | TEXT | publication title |
| summary | TEXT | short summary |
| source_name / source_url | TEXT | where it came from |
| published_at | TIMESTAMP | publication date |
| raw_text | TEXT | full text used for assessment |
| content_hash | TEXT | sha256 dedupe key (unique) |
| status | TEXT | new, relevant, assessing, reviewing, in_progress, closed, not_applicable |
| priority | TEXT | low, medium, high (set by assessment) |
| jurisdiction | TEXT | UK for the PoC |
| fixture_key | TEXT | links to canned assessment for offline demo |
| embedding | FLOAT[256] | Model2Vec vector for similarity ranking |

Demo fixture JSON may include a `demo` object (`status`, optional `task_statuses`,
`reject_recommendations`, `reject_controls`) so cold-start seeding advances selected
items into every lifecycle stage with related assessments, gaps, recommendations and
tasks already in place.

## Relationships

- assessed by [ImpactAssessment](impact-assessment.md)
- routed via [DepartmentAlignment](department-alignment.md)
- produces [GapItems](gap-item.md) and [RemediationTasks](remediation-task.md)
- lifecycle described in [regulatory change lifecycle](../processes/regulatory-change-lifecycle.md)
