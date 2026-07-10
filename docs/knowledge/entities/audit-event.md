---
type: table
title: AuditEvent
description: Append-only audit trail of every status, assignment and review decision in the system.
resource: duckdb://tracker/audit_events
tags: [entity, audit]
timestamp: 2026-07-10
---

# AuditEvent (`audit_events`)

Every lifecycle transition, control link decision, routing confirmation, recommendation
decision and task update writes one append-only row. The change detail page renders the
trail filtered to the change and its child entities.

## Schema

| Column | Type | Notes |
| --- | --- | --- |
| id | TEXT | primary key |
| ts | TIMESTAMP | when |
| actor | TEXT | user role or system component |
| entity_type | TEXT | change, task, recommendation, alignment, ... |
| entity_id | TEXT | subject row |
| action | TEXT | e.g. status_compliant, control_confirmed, task_done |
| detail | TEXT | free-text context |
