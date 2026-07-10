---
type: metric
title: Open changes
description: Count of regulatory changes not yet compliant or dismissed, by lifecycle status.
tags: [metric, changes]
timestamp: 2026-07-10
---

# Open changes

Number of [RegulatoryChanges](../entities/regulatory-change.md) whose status is not
`compliant` or `dismissed`, broken down by lifecycle stage.

```sql
SELECT status, count(*) FROM changes
WHERE status NOT IN ('compliant', 'dismissed')
GROUP BY status;
```

Shown on the Inbox via the status filter counts.
