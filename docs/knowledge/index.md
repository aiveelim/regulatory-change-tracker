---
type: index
title: Regulatory Change Tracker knowledge bundle
description: OKF v0.1 knowledge catalogue for the Regulatory Change Tracker PoC - processes, entities, systems, metrics and monitored sources.
okf_version: "0.1"
tags: [okf, compliance, fca, regulatory-change]
timestamp: 2026-07-10
---

# Regulatory Change Tracker - knowledge bundle

This bundle catalogues the knowledge behind the Regulatory Change Tracker proof of
concept: an automated pipeline that detects regulatory changes from the UK FCA, the
US CFTC and NFA, and the LME/CME/ICE exchanges (rule filings and disciplinary
notices), assesses their impact on the firm's control library, aligns them to
responsible departments, identifies gaps and tracks remediation to a compliant state.

## Processes

- [Regulatory change lifecycle](processes/regulatory-change-lifecycle.md)
- [Triage](processes/triage.md)
- [Impact assessment](processes/impact-assessment.md)
- [Department alignment](processes/department-alignment.md)
- [Gap analysis and recommendations](processes/gap-analysis.md)
- [Remediation](processes/remediation.md)
- [Clearing and margin management](processes/clearing-margin.md)
- [Execution and transaction reporting](processes/execution-transaction-reporting.md)
- [Market making surveillance](processes/market-making-surveillance.md)
- [Structured product governance](processes/structured-product-governance.md)

## Entities

- [RegulatoryChange](entities/regulatory-change.md)
- [Control](entities/control.md)
- [Department](entities/department.md)
- [ImpactAssessment](entities/impact-assessment.md)
- [DepartmentAlignment](entities/department-alignment.md)
- [GapItem](entities/gap-item.md)
- [Recommendation](entities/recommendation.md)
- [RemediationTask](entities/remediation-task.md)
- [AuditEvent](entities/audit-event.md)

## Systems

- [Streamlit application](systems/streamlit-app.md)
- [DuckDB store](systems/duckdb-store.md)
- [Multi-source ingestion](systems/multi-source-ingestion.md)
- [Tiered AI pipeline](systems/tiered-ai-pipeline.md)

## Metrics

- [Open changes](metrics/open-changes.md)
- [Open gaps by department and category](metrics/open-gaps.md)
- [Recommendation acceptance rate](metrics/recommendation-acceptance-rate.md)
- [Mean time to compliant](metrics/mean-time-to-compliant.md)
- [LLM token spend](metrics/llm-token-spend.md)

## Sources

- [FCA News RSS](sources/fca-news-rss.md)
- [FCA Publications RSS](sources/fca-publications-rss.md)
- [FCA Policy Statements page](sources/fca-policy-statements-page.md)
- [CFTC Enforcement Press Releases RSS](sources/cftc-enforcement-rss.md)
- [CFTC Federal Register rules (JSON API)](sources/cftc-federal-register-rules.md)
- [NFA RSS feeds](sources/nfa-rss-feeds.md)
- [LME Notices API](sources/lme-notices.md)
- [CME Notice Search API](sources/cme-notices.md)
- [ICE Futures notices and circulars API](sources/ice-notices.md)
