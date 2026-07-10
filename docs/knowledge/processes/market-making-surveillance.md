---
type: process
title: Market making surveillance
description: Modelled Marex-style business process - principal market making in commodities and the market abuse surveillance wrapped around it.
tags: [market-making, surveillance, mar, position-limits, marex]
timestamp: 2026-07-10
---

# Market making surveillance

The Market Making [department](../entities/department.md) prices metals, agriculture,
energy and financial securities as principal. The modelled process covers:

- order- and trade-level market abuse surveillance with STOR submission
  ([Control](../entities/control.md) MM-01, owned by Compliance & Financial Crime);
- commodity position limits monitoring and breach escalation (MM-02);
- principal trading conflicts and market making agreement obligations (MM-03);
- benchmark contribution controls for reference prices (MM-04).

Changes touching MAR, MiFID II position limits or the BMR typically route here - the
bundled Market Watch fixture in the demo exercises exactly this path.
