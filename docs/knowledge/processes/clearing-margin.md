---
type: process
title: Clearing and margin management
description: Modelled Marex-style business process - clearing client business on exchanges and CCPs, margining and client money protection.
tags: [clearing, margin, cass, ccp, marex]
timestamp: 2026-07-10
---

# Clearing and margin management

The Clearing [department](../entities/department.md) is the interface between clients and
more than 60 exchanges and CCPs. The modelled process covers:

- client money segregation and daily CASS 7 reconciliations
  ([Control](../entities/control.md) CL-01, owned by Treasury & Client Assets);
- intraday and end-of-day margin calls, cover monitoring and close-out (CL-02);
- CCP default fund contributions and client porting arrangements (CL-03);
- exchange and CCP connectivity controls, conformance testing and kill switches (CL-04).

Regulatory changes touching CASS, EMIR or MIFIDPRU typically route here - see
[department alignment](department-alignment.md).
