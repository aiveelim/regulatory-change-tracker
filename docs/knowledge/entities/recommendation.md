---
type: table
title: Recommendation
description: A recommended change or update to workflow, process or tooling that would close a gap.
resource: duckdb://tracker/recommendations
tags: [entity, recommendations]
timestamp: 2026-07-10
---

# Recommendation (`recommendations`)

The actionable half of a [GapItem](gap-item.md): what should change in the firm's
workflow, process or tooling.

## Schema

| Column | Type | Notes |
| --- | --- | --- |
| id | TEXT | primary key |
| gap_id / change_id | TEXT | originating gap and change |
| description | TEXT | the recommended change/update |
| effort | TEXT | small, medium, large |
| status | TEXT | proposed, accepted, rejected, converted |
| reject_reason | TEXT | recorded when rejected |

## Lifecycle

`proposed` -> Compliance Lead review -> `converted` (auto-creates a pre-assigned
[RemediationTask](remediation-task.md)) or `rejected` with reason. Acceptance rates feed
the [recommendation acceptance rate metric](../metrics/recommendation-acceptance-rate.md).
