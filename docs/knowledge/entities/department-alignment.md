---
type: table
title: DepartmentAlignment
description: A routing link between a regulatory change and a department/compliance team, with confidence and rationale.
resource: duckdb://tracker/alignments
tags: [entity, routing, alignment]
timestamp: 2026-07-10
---

# DepartmentAlignment (`alignments`)

Produced by the [department alignment process](../processes/department-alignment.md) from
embedding similarity, control-ownership inheritance and LLM suggestions.

## Schema

| Column | Type | Notes |
| --- | --- | --- |
| id | TEXT | primary key |
| change_id | TEXT | the routed [RegulatoryChange](regulatory-change.md) |
| department_id | TEXT | target [Department](department.md) |
| confidence | DOUBLE | routing confidence 0-1 |
| rationale | TEXT | signal that produced the suggestion |
| status | TEXT | suggested, confirmed, rejected |

Confirming an alignment notifies the department's compliance team.
