---
type: log
title: Bundle change log
description: Chronological record of changes to this knowledge bundle.
timestamp: 2026-07-10
---

# Change log

## 2026-07-16

- Added two read-only Oversight pages/personas: a **Team manager** page (team roster
  and per-person workload, a random quality-assurance sample of completed/waived work
  with automatic flagging of missing evidence or waive reasons, and an overdue/blocked/
  decisions attention list, scoped by compliance team) and an **Internal audit** page
  (population-wide exception testing, random sample-based vouching of changes end to end,
  and a filterable audit trail with a segregation-of-duties view). Registered both in the
  `st.navigation` router and documented them in the user guide and functional architecture.
- Extended coverage beyond UK FCA: added source concepts for CFTC enforcement RSS,
  CFTC Federal Register rules (JSON API), NFA RSS feeds, LME notices, CME notice
  search and ICE Futures notices/circulars.
- Generalised the FCA ingestion system concept into
  [Multi-source ingestion](systems/multi-source-ingestion.md) covering RSS, JSON
  listing APIs (GET/POST, embedded-HTML items) and page monitors, with
  jurisdiction/category metadata and per-item disciplinary detection.
- Pre-canned demo fixtures now advance into every lifecycle stage (`new` through
  `compliant` plus `dismissed`) with representative permutations of task status,
  recommendation review state, control-link decisions, priority/severity and
  UK/US jurisdiction.

## 2026-07-10

- Initial bundle created alongside the Regulatory Change Tracker PoC.
- Added process, entity, system, metric and source concepts covering the full
  detect -> assess -> align -> gap -> remediate -> compliant pipeline.
