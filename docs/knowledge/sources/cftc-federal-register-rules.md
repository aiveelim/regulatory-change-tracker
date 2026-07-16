---
type: data_source
title: CFTC Federal Register rules (JSON API)
description: CFTC proposed and final rules via the Federal Register documents API.
resource: https://www.federalregister.gov/api/v1/documents.json
tags: [source, cftc, json-api, us, rule-filing]
timestamp: 2026-07-16
---

# CFTC Federal Register rules (JSON API)

Proposed and final CFTC rulemakings (jurisdiction **US**, category **rule_filing**).
The CFTC's own Federal Register RSS feeds on `comments.cftc.gov` reject non-browser
clients (403), so the tracker uses the official
[Federal Register API](https://www.federalregister.gov/developers/documentation/api/v1)
instead - two configured sources filter documents by agency
`commodity-futures-trading-commission` and type `RULE` / `PRORULE`.

- Polled by [Multi-source ingestion](../systems/multi-source-ingestion.md) as
  `json_api` sources; field mapping (`results` items, `title`, `abstract`,
  `html_url`, `publication_date`) lives in the source `config`.
- Citation: [CFTC Federal Register documents](https://www.federalregister.gov/agencies/commodity-futures-trading-commission).
