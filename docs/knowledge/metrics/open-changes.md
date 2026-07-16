---
type: metric
title: Open changes
description: Count of regulatory changes not yet closed or marked not applicable, by lifecycle status.
tags: [metric, changes]
timestamp: 2026-07-10
---

# Open changes

Number of [RegulatoryChanges](../entities/regulatory-change.md) whose status is not
`closed` or `not_applicable`, broken down by lifecycle stage.

```sql
SELECT status, count(*) FROM changes
WHERE status NOT IN ('closed', 'not_applicable')
GROUP BY status;
```

Shown on the Inbox via the status filter counts.
