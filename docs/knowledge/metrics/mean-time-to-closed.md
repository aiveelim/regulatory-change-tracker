---
type: metric
title: Mean time to closed
description: Average elapsed time from change detection to closed.
tags: [metric, sla, lifecycle]
timestamp: 2026-07-10
---

# Mean time to closed

Average time from a [RegulatoryChange](../entities/regulatory-change.md) being created to
its `status_closed` [audit event](../entities/audit-event.md).

```sql
SELECT avg(e.ts - c.created_at)
FROM changes c
JOIN audit_events e ON e.entity_id = c.id AND e.action = 'status_closed';
```

The key end-to-end effectiveness measure for the
[regulatory change lifecycle](../processes/regulatory-change-lifecycle.md).
