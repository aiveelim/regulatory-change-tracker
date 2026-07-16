---
type: data_source
title: LME Notices API
description: London Metal Exchange member notices, clearing circulars and press releases, including disciplinary notices.
resource: https://www.lme.com/Lme-api/MemberNoticesSearchApi/Get
tags: [source, lme, json-api, uk, notice, disciplinary]
timestamp: 2026-07-16
---

# LME Notices API

Member notices, clearing circulars and press releases from the London Metal Exchange
(jurisdiction **UK**, default category **notice**). This is the JSON endpoint behind
the [lme.com News listing](https://www.lme.com/en/News) - the page itself is
JavaScript-rendered, so the tracker consumes the underlying
`MemberNoticesSearchApi/Get` API directly (one change per notice).

Each item carries a topic classification (`Categories`); items tagged
**Disciplinary** (e.g. fixed penalty notices, enforcement settlements) are stored
with category `disciplinary` automatically.

- Polled by [Multi-source ingestion](../systems/multi-source-ingestion.md) as a
  `json_api` source; field mapping (`Results` items, `Title`, `Description`, `Url`,
  `Date`, `Categories`) lives in the source `config`.
- Sample response saved at `tests/fixtures/lme_notices.json` for parser tests.
- lme.com sits behind Cloudflare bot protection: polls from unattended clients may
  receive `403` challenge pages, recorded as `error: HTTPStatusError` on the source.
  The parser is exercised offline via the saved fixture.
