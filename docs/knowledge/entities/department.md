---
type: table
title: Department
description: An organisational unit modelled on a UK commodities broker/clearer - business segments and support functions, each with a responsible compliance team.
resource: duckdb://tracker/departments
tags: [entity, departments, organisation]
timestamp: 2026-07-10
---

# Department (`departments`)

Eleven seeded departments mirror a typical commodities broker/clearer organisation: the business segments (Clearing,
Agency & Execution - Energy, Agency & Execution - Securities & Prime Services, Market
Making, Hedging & Investment Solutions) and support functions (Operations & Settlements,
Treasury & Client Assets, Risk, Compliance & Financial Crime, Regulatory Reporting,
Technology).

## Schema

| Column | Type | Notes |
| --- | --- | --- |
| id | TEXT | primary key |
| name | TEXT | department name |
| function_type | TEXT | segment or support |
| head | TEXT | department head (default task assignee) |
| compliance_team | TEXT | e.g. Clearing Compliance, Markets Compliance, Central Compliance |
| keywords | TEXT | routing keywords (LME, CCP, CASS, prime brokerage, ...) |
| embedding | FLOAT[256] | routing vector for [department alignment](../processes/department-alignment.md) |
