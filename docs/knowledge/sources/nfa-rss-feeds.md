---
type: data_source
title: NFA RSS feeds
description: NFA Notices to Members, News Releases (incl. disciplinary announcements) and CFTC Rule Submission Letters.
resource: https://www.nfa.futures.org/news/rss.asp
tags: [source, nfa, rss, us, notice, disciplinary, rule-filing]
timestamp: 2026-07-16
---

# NFA RSS feeds

Three feeds from the National Futures Association, the US self-regulatory
organisation for the derivatives industry (jurisdiction **US**):

| Source | Feed | Category |
| --- | --- | --- |
| NFA Notices to Members | `nfa.futures.org/rss/noticesRSS.xml` | notice |
| NFA News Releases | `nfa.futures.org/rss/newsReleasesRSS.xml` | disciplinary |
| NFA CFTC Rule Submissions | `nfa.futures.org/rss/ruleSubmissionsRSS.xml` | rule_filing |

Notices to Members carry supervision, registration and compliance-rule guidance for
FCM/IB members; News Releases carry disciplinary announcements; Rule Submissions
track NFA rule changes filed with the CFTC.

- Polled by [Multi-source ingestion](../systems/multi-source-ingestion.md) as
  standard RSS feeds.
- Feed index: [NFA RSS feeds](https://www.nfa.futures.org/news/rss.asp).
