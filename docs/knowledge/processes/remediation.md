---
type: process
title: Remediation
description: Working accepted recommendations as tasks through to done or waived, gating the change to closed.
tags: [remediation, tasks, closed]
timestamp: 2026-07-10
---

# Remediation

Accepted recommendations become [RemediationTasks](../entities/remediation-task.md),
pre-assigned to the responsible [department's](../entities/department.md) head with the
department's compliance team notified.

Task states: `open` -> `in_progress` -> (`blocked` <->) -> `done`, or `waived` with a
recorded reason. Completing a task closes its originating
[gap](../entities/gap-item.md); evidence notes are stored on the task.

The parent [regulatory change](../entities/regulatory-change.md) can only move to
`closed` when every task is `done` or `waived` - enforced by the
[Streamlit application](../systems/streamlit-app.md) and visible in the
[mean time to closed metric](../metrics/mean-time-to-closed.md).
