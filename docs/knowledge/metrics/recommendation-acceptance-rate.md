---
type: metric
title: Recommendation acceptance rate
description: Share of AI-proposed recommendations accepted (converted to tasks) versus rejected by the Compliance Lead.
tags: [metric, recommendations, ai-quality]
timestamp: 2026-07-10
---

# Recommendation acceptance rate

Proxy for the usefulness of the AI-drafted [recommendations](../entities/recommendation.md):

```sql
SELECT
  count(*) FILTER (status = 'converted') * 1.0 /
  nullif(count(*) FILTER (status IN ('converted', 'rejected')), 0) AS acceptance_rate
FROM recommendations;
```

A falling rate signals the [tiered AI pipeline](../systems/tiered-ai-pipeline.md) needs
prompt or threshold tuning.
