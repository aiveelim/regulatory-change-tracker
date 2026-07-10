---
type: table
title: RemediationTask
description: A unit of remediation work created from an accepted recommendation or ad hoc, tracked to done or waived.
resource: duckdb://tracker/tasks
tags: [entity, tasks, remediation]
timestamp: 2026-07-10
---

# RemediationTask (`tasks`)

Created automatically when a [Recommendation](recommendation.md) is accepted (pre-assigned
to the aligned [department's](department.md) head) or manually for ad hoc work.

## Schema

| Column | Type | Notes |
| --- | --- | --- |
| id | TEXT | primary key |
| change_id | TEXT | parent [RegulatoryChange](regulatory-change.md) |
| gap_id / recommendation_id | TEXT | provenance links (nullable for ad hoc) |
| title / description | TEXT | the work |
| owner | TEXT | assignee |
| department_id | TEXT | responsible department |
| due_date | DATE | optional |
| status | TEXT | open, in_progress, blocked, done, waived |
| waive_reason | TEXT | required when waived |
| evidence | TEXT | completion evidence notes |

All open tasks must be `done` or `waived` before the parent change can reach `compliant` -
see [remediation](../processes/remediation.md).
