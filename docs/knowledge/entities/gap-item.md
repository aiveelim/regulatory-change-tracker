---
type: table
title: GapItem
description: An identified gap between what a regulation requires and the current state of a control or process.
resource: duckdb://tracker/gaps
tags: [entity, gap-analysis]
timestamp: 2026-07-10
---

# GapItem (`gaps`)

Produced by the [gap analysis process](../processes/gap-analysis.md) for each aligned
change.

## Schema

| Column | Type | Notes |
| --- | --- | --- |
| id | TEXT | primary key |
| change_id | TEXT | originating [RegulatoryChange](regulatory-change.md) |
| department_id | TEXT | responsible [Department](department.md) (set on task creation) |
| category | TEXT | process, workflow, tooling or control |
| severity | TEXT | low, medium, high, critical |
| requirement | TEXT | what the regulation requires |
| current_state | TEXT | assumed/observed current state |
| description | TEXT | the gap itself |
| status | TEXT | open or closed |

Each gap carries one or more [Recommendations](recommendation.md); closing the resulting
[task](remediation-task.md) closes the gap.
