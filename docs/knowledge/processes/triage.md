---
type: process
title: Triage
description: Compliance Lead review of newly detected regulatory changes to decide applicability and priority.
tags: [triage, inbox, compliance-lead]
timestamp: 2026-07-10
---

# Triage

Newly detected [regulatory changes](../entities/regulatory-change.md) arrive in the inbox
with a Tier 1 relevance score and heuristic priority from the
[tiered AI pipeline](../systems/tiered-ai-pipeline.md).

The Compliance Lead:

- opens the change and reviews the source text and Tier 1 candidate controls;
- moves applicable changes to `relevant` and onwards to `assessing`;
- dismisses non-applicable changes with the reason recorded as an
  [audit event](../entities/audit-event.md).

Low-scoring changes are auto-marked low priority and never invoke the Tier 2 LLM unless
a user explicitly requests it.
