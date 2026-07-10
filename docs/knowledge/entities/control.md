---
type: table
title: Control
description: An internal control in the firm's control library, owned by a department and mapped to FCA sourcebooks.
resource: duckdb://tracker/controls
tags: [entity, controls, control-library]
timestamp: 2026-07-10
---

# Control (`controls`)

The seeded library holds ~23 controls mapped to Marex-style business processes - see
[clearing and margin](../processes/clearing-margin.md),
[execution and transaction reporting](../processes/execution-transaction-reporting.md),
[market making surveillance](../processes/market-making-surveillance.md) and
[structured product governance](../processes/structured-product-governance.md).

## Schema

| Column | Type | Notes |
| --- | --- | --- |
| id | TEXT | primary key |
| code | TEXT | e.g. CL-01, MM-02, FW-05 |
| name / description | TEXT | control statement |
| owner | TEXT | named owner |
| department_id | TEXT | owning [Department](department.md) |
| sourcebooks | TEXT | FCA sourcebooks served (CASS, MAR, COBS, ...) |
| keywords | TEXT | terms used by the Tier 1 rule tagger |
| embedding | FLOAT[256] | Model2Vec vector, computed at seed time |
