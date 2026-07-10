---
type: metric
title: Mean time to compliant
description: Average elapsed time from change detection to compliant closure.
tags: [metric, sla, lifecycle]
timestamp: 2026-07-10
---

# Mean time to compliant

Average time from a [RegulatoryChange](../entities/regulatory-change.md) being created to
its `status_compliant` [audit event](../entities/audit-event.md).

```sql
SELECT avg(e.ts - c.created_at)
FROM changes c
JOIN audit_events e ON e.entity_id = c.id AND e.action = 'status_compliant';
```

The key end-to-end effectiveness measure for the
[regulatory change lifecycle](../processes/regulatory-change-lifecycle.md).
