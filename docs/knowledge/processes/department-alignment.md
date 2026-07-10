---
type: process
title: Department alignment
description: Routing an assessed regulatory change to the departments and compliance teams responsible for acting on it.
tags: [routing, departments, compliance-teams]
timestamp: 2026-07-10
---

# Department alignment

After assessment, the change is routed to the [departments](../entities/department.md) most
likely responsible, producing [DepartmentAlignment](../entities/department-alignment.md)
records from three signals:

1. **Embedding similarity** between the change text and each department profile;
2. **Control ownership inheritance** - departments owning linked
   [controls](../entities/control.md) are suggested automatically;
3. **LLM suggestion** - the Tier 2 agent proposes departments with rationale.

The Compliance Lead confirms or overrides each routing. Confirmation notifies the
department's compliance team (e.g. Clearing Compliance, Markets Compliance, Central
Compliance). Example routings from the demo fixtures: a CASS policy statement routes to
Clearing and Treasury & Client Assets; a Market Watch on surveillance routes to Market
Making and Compliance & Financial Crime.
