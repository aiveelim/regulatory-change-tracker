---
type: data_source
title: ICE Futures notices and circulars API
description: ICE Futures US exchange and disciplinary notices and ICE Futures Europe circulars via the sitesearchservice API.
resource: https://www.ice.com/api/sitesearchservice/v1/search/websitenotices
tags: [source, ice, json-api, us, uk, notice, disciplinary]
timestamp: 2026-07-16
---

# ICE Futures notices and circulars API

Exchange notices, disciplinary notices and circulars from ICE's futures exchanges.
The listing pages ([futures-us/notices](https://www.ice.com/futures-us/notices),
[futures-europe/circulars](https://www.ice.com/futures-europe/circulars)) are
JavaScript-rendered; the tracker consumes the underlying
`sitesearchservice/v1/search/websitenotices` API. **The endpoint requires POST**
(GET returns 500) with parameters in the query string - captured by observing the
pages' network calls.

Three configured sources, one change per notice:

| Source | `searchCollections` | Jurisdiction | Category |
| --- | --- | --- | --- |
| ICE Futures US Exchange Notices | `futures_us_exchange_notice` | US | notice |
| ICE Futures US Disciplinary Notices | `futures_us_disciplinary_notice` | US | disciplinary |
| ICE Futures Europe Circulars | `futures_europe_circulars` | UK | notice |

The `{year}` URL token rolls automatically at poll time. Items link to the
underlying PDF (`publicdocs/...`) and carry `pubDate`, notice number and cited
exchange rules.

- Polled by [Multi-source ingestion](../systems/multi-source-ingestion.md) as
  `json_api` sources with `method: POST` in the source `config`.
- Sample response saved at `tests/fixtures/ice_disciplinary.json` for parser tests.
