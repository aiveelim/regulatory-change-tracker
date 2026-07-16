---
type: process
title: Regulatory change lifecycle
description: End-to-end lifecycle of a detected regulatory change from ingestion to compliant closure.
tags: [lifecycle, workflow, compliance]
timestamp: 2026-07-10
---

# Regulatory change lifecycle

Statuses: `new` -> `triaged` -> `assessing` -> `aligning` -> `remediating` -> `compliant`,
with `dismissed` for non-applicable items.

## Stages

1. **Detection** - the [multi-source ingestion system](../systems/multi-source-ingestion.md) polls monitored
   [sources](../sources/fca-news-rss.md) and stores deduplicated
   [RegulatoryChange](../entities/regulatory-change.md) records.
2. **[Triage](triage.md)** - the Compliance Lead reviews the inbox and decides applicability.
3. **[Impact assessment](impact-assessment.md)** - tiered scoring against the
   [Control](../entities/control.md) library.
4. **[Department alignment](department-alignment.md)** - routing to the responsible
   [Department](../entities/department.md) and compliance team.
5. **[Gap analysis](gap-analysis.md)** - discrete [gap items](../entities/gap-item.md) with
   [recommendations](../entities/recommendation.md).
6. **[Remediation](remediation.md)** - accepted recommendations become
   [tasks](../entities/remediation-task.md); the change reaches `compliant` only when all
   tasks are done or waived.

## Gates

- A change cannot enter `remediating` while any recommendation is still proposed.
- A change cannot be `compliant` while any task is open, in progress or blocked.

Diagrams: see the [process workflow diagrams](../../process-workflows.md).
