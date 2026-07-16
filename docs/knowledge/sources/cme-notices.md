---
type: data_source
title: CME Notice Search API
description: CME Group Market Regulation notices (rule filings, MRANs, position limit notices) and disciplinary notices.
resource: https://www.cmegroup.com/notices.html
tags: [source, cme, json-api, us, rule-filing, disciplinary]
timestamp: 2026-07-16
---

# CME Notice Search API

CME Group publishes rule filings, Market Regulation Advisory Notices (MRANs),
position limit notices and disciplinary actions for CME/CBOT/NYMEX/COMEX through its
[Notice Search](https://www.cmegroup.com/notices.html) tool (jurisdiction **US**).
The page is backed by a JSON endpoint
(`.../notices/jcr:content/.../search_sort_filter_d.ssfajax.<page>.<sort>.<from>.<to>.<topic>.json`)
whose items embed small HTML fragments; the tracker parses each fragment with
BeautifulSoup (title link, notice date, primary topic).

Two configured sources use topic filter `4` (Market Regulation):

- **CME Market Regulation Notices** - category `rule_filing`; items under
  `/notices/disciplinary/` are re-flagged `disciplinary`.
- **CME Disciplinary Notices** - the same endpoint with `?search=disciplinary`,
  category `disciplinary`.

The `{from_date}`/`{to_date}` URL tokens roll automatically at poll time. Note: CME
applies IP-level bot protection; polls from blocked networks record an `error:`
status and the demo falls back to fixtures. Yearly CFTC rule-filing catalogues are
PDFs and are not ingested per-item.

- Polled by [Multi-source ingestion](../systems/multi-source-ingestion.md) as
  `json_api` sources with `html_item` selectors in the source `config`.
- Sample response saved at `tests/fixtures/cme_notices.json` for parser tests.
