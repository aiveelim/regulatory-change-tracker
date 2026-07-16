---
type: system
title: Multi-source ingestion
description: Poll-on-demand ingestion of regulator RSS feeds, exchange JSON listing APIs and monitored pages with content-hash deduplication.
tags: [system, ingestion, fca, cftc, nfa, lme, cme, ice, rss, json-api]
timestamp: 2026-07-16
---

# Multi-source ingestion

`src/ingestion.py` fetches the configured [sources](../sources/fca-news-rss.md) with
httpx + feedparser + BeautifulSoup. Three source types are supported, selected per
source in `data/fixtures/sources.json`:

- **RSS feeds** (`rss`) - FCA news/publications, CFTC enforcement, NFA notices/news
  releases/rule submissions. Each entry becomes a
  [RegulatoryChange](../entities/regulatory-change.md) candidate.
- **JSON listing APIs** (`json_api`) - LME notices, CME notice search, ICE Futures
  notices/circulars and the Federal Register API (CFTC proposed/final rules). Parser
  settings (item path, field keys, optional embedded-HTML selectors, GET/POST) live in
  the source's `config` JSON, so new venues rarely need code changes. Rolling
  `{year}`/`{from_date}`/`{to_date}` URL tokens are substituted at poll time. One
  change is created per listed notice or filing.
- **Monitored pages** (`page`) - the page body is hashed; when it moves, a "page
  updated" change marker is registered for human review.

Every change carries the source's **jurisdiction** (UK/US) and **category**
(rule_filing / disciplinary / notice / news). Individual items on mixed feeds are
re-flagged `disciplinary` when disciplinary markers (e.g. LME notice classification,
CME disciplinary URLs, "summary fine" titles) are detected.

A sha256 content hash of title + summary + raw text + link dedupes repeats. Other
entry paths:

- **Manual entry** - a paste form on the Inbox creates changes directly.
- **Fixtures** - curated FCA items plus one item per US/exchange venue (CFTC final
  rule, NFA notice, LME disciplinary, CME MRAN, ICE circular) load idempotently so
  the demo works with no network access.

Polling runs on demand ("Poll sources now") plus a throttled auto-poll on app load
(at most every 30 minutes), because Streamlit Community Cloud has no background
scheduler. Fetch errors are swallowed into a per-source `error:` status so blocked
networks never break the demo.
