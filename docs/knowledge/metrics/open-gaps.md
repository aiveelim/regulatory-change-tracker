---
type: metric
title: Open gaps by department and category
description: Count of open gap items grouped by responsible department and gap category.
tags: [metric, gaps]
timestamp: 2026-07-10
---

# Open gaps by department and category

Open [GapItems](../entities/gap-item.md) grouped by [Department](../entities/department.md)
and category (process, workflow, tooling, control).

```sql
SELECT d.name, g.category, count(*)
FROM gaps g LEFT JOIN departments d ON d.id = g.department_id
WHERE g.status = 'open'
GROUP BY d.name, g.category;
```

Rendered interactively on the Gap register page with department/category/severity filters.
