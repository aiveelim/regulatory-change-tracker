---
type: system
title: DuckDB store
description: Embedded DuckDB database holding all entities and embeddings, with native vector similarity ranking.
resource: duckdb://tracker
tags: [system, duckdb, vector-search]
timestamp: 2026-07-10
---

# DuckDB store

A single DuckDB file (`data/tracker.duckdb`) holds every entity table plus notifications
and AI usage logs. Embeddings are stored as fixed-size `FLOAT[256]` `ARRAY` columns and
ranked natively in SQL:

```sql
SELECT c.*, 1 - array_cosine_distance(c.embedding, ?) AS sim
FROM controls c
ORDER BY array_cosine_distance(c.embedding, ?) ASC
LIMIT 8;
```

At PoC scale (tens of controls, hundreds of changes) brute-force scanning is instant. The
documented scale-up path is DuckDB's experimental `vss` extension (HNSW indexes) or a
hosted MotherDuck/Postgres backend.

Storage is ephemeral on Streamlit Community Cloud: the store re-seeds itself from
`data/fixtures/` on every cold start, which keeps the hosted demo resettable.
