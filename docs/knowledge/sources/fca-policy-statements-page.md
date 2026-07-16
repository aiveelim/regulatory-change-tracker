---
type: data_source
title: FCA Policy Statements page
description: Monitored FCA search page listing policy statements; changes to the page register a review marker.
resource: https://www.fca.org.uk/publications/search-results?np_category=policy%20statements
tags: [source, fca, page-monitor, uk]
timestamp: 2026-07-10
---

# FCA Policy Statements page

A monitored listing page (not a feed). [Multi-source ingestion](../systems/multi-source-ingestion.md) hashes
the page body on each poll; when the hash moves, a "page updated" change marker is created
for a human to review the new publications.

- Citation: [FCA policy statements](https://www.fca.org.uk/publications/search-results?np_category=policy%20statements).
