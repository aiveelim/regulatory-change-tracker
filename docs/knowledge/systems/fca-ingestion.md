---
type: system
title: FCA ingestion
description: Poll-on-demand ingestion of FCA RSS feeds and monitored pages with content-hash deduplication.
tags: [system, ingestion, fca, rss]
timestamp: 2026-07-10
---

# FCA ingestion

`src/ingestion.py` fetches the configured [sources](../sources/fca-news-rss.md) with
httpx + feedparser:

- **RSS feeds** - each entry becomes a [RegulatoryChange](../entities/regulatory-change.md)
  candidate; a sha256 content hash of title + summary + link dedupes repeats.
- **Monitored pages** - the page body is hashed; when it moves, a "page updated" change
  marker is registered for human review.
- **Manual entry** - a paste form on the Inbox creates changes directly.
- **Fixtures** - three curated FCA-style items (CASS policy statement, Market Watch
  surveillance letter, operational resilience consultation) load idempotently so the demo
  works with no network access.

Polling runs on demand ("Poll sources now") plus a throttled auto-poll on app load
(at most every 30 minutes), because Streamlit Community Cloud has no background
scheduler.
