---
type: process
title: Gap analysis and recommendations
description: Comparing what a regulation requires against current controls and processes, producing categorized gaps and actionable recommendations.
tags: [gap-analysis, recommendations, remediation-planning]
timestamp: 2026-07-10
---

# Gap analysis and recommendations

For each aligned change, the Tier 2 agent compares what the regulation requires against
the assumed current state of the linked controls and processes, producing discrete
[GapItem](../entities/gap-item.md) records categorized as `process`, `workflow`, `tooling`
or `control`, each with a severity.

Every gap carries a [Recommendation](../entities/recommendation.md) - a concrete change or
update to a workflow, process or tool, with an effort estimate. The Compliance Lead:

- **accepts** - a [RemediationTask](../entities/remediation-task.md) is auto-created,
  pre-assigned to the aligned department's head;
- **edits** - refines the recommendation text or effort before deciding;
- **rejects** - records a reason; the gap closes if no other open recommendation remains.

All decisions are [audited](../entities/audit-event.md). The firm-wide view lives in the
Gap register, which feeds the [open gaps metric](../metrics/open-gaps.md) and the
[recommendation acceptance rate](../metrics/recommendation-acceptance-rate.md).
