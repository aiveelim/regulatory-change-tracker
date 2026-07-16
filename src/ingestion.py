"""FCA source polling: RSS + page fetch, content-hash dedupe, manual entry."""

from __future__ import annotations

import hashlib

import httpx

from . import db

FETCH_TIMEOUT = 12.0
USER_AGENT = "RegulatoryChangeTracker-PoC/0.1 (compliance monitoring demo)"


def content_hash(*parts: str) -> str:
    return hashlib.sha256("||".join(p.strip() for p in parts).encode("utf-8")).hexdigest()


def add_change(
    title: str,
    summary: str,
    raw_text: str,
    source_name: str,
    source_url: str,
    published_at,
    fixture_key: str | None = None,
    actor: str = "system",
) -> str | None:
    """Insert a change if its content hash is new. Returns change id or None if duplicate."""
    h = content_hash(title, summary or "", raw_text or "", source_url or "")
    if db.q("SELECT id FROM changes WHERE content_hash = ?", [h]):
        return None
    change_id = db.new_id()
    db.x(
        """INSERT INTO changes (id, title, summary, source_name, source_url, published_at,
           raw_text, content_hash, status, priority, jurisdiction, fixture_key, created_at, embedding)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'new', NULL, 'UK', ?, ?, NULL)""",
        [change_id, title, summary, source_name, source_url, published_at, raw_text, h, fixture_key, db.now()],
    )
    db.audit(actor, "change", change_id, "created", f"from {source_name}")
    return change_id


def load_demo_fixtures(actor: str = "system") -> int:
    """Load bundled FCA fixture items (idempotent thanks to hash dedupe)."""
    added = 0
    for item in db.load_fixture("fca_demo_changes.json"):
        cid = add_change(
            title=item["title"],
            summary=item["summary"],
            raw_text=item["raw_text"],
            source_name=item["source_name"],
            source_url=item["source_url"],
            published_at=item["published_at"],
            fixture_key=item["fixture_key"],
            actor=actor,
        )
        if cid:
            added += 1
    return added


def poll_source(source: dict, limit: int = 10) -> tuple[int, str]:
    """Poll one source. Returns (new_items, status)."""
    try:
        if source["source_type"] == "rss":
            new = _poll_rss(source, limit)
        else:
            new = _poll_page(source)
        status = "ok"
    except Exception as exc:  # network blocked / feed down: demo still works via fixtures
        new, status = 0, f"error: {type(exc).__name__}"
    db.x(
        "UPDATE sources SET last_checked = ?, last_status = ? WHERE id = ?",
        [db.now(), status, source["id"]],
    )
    return new, status


def _poll_rss(source: dict, limit: int) -> int:
    import feedparser

    resp = httpx.get(
        source["url"], timeout=FETCH_TIMEOUT, headers={"User-Agent": USER_AGENT}, follow_redirects=True
    )
    resp.raise_for_status()
    feed = feedparser.parse(resp.content)
    added = 0
    for entry in feed.entries[:limit]:
        title = getattr(entry, "title", "").strip()
        if not title:
            continue
        summary = getattr(entry, "summary", "") or ""
        link = getattr(entry, "link", source["url"])
        published = None
        if getattr(entry, "published_parsed", None):
            import calendar
            from datetime import UTC, datetime

            # published_parsed is a UTC struct_time: use timegm, not mktime
            # (mktime would misread it as local time). Stored naive-UTC like db.now().
            published = datetime.fromtimestamp(
                calendar.timegm(entry.published_parsed), tz=UTC
            ).replace(tzinfo=None)
        cid = add_change(
            title=title,
            summary=summary[:2000],
            raw_text=summary,
            source_name=source["name"],
            source_url=link,
            published_at=published,
        )
        if cid:
            added += 1
    return added


def _poll_page(source: dict) -> int:
    """Hash a listing page; register a change marker when its content moves."""
    resp = httpx.get(
        source["url"], timeout=FETCH_TIMEOUT, headers={"User-Agent": USER_AGENT}, follow_redirects=True
    )
    resp.raise_for_status()
    page_hash = content_hash(source["url"], resp.text[:20000])
    if db.q("SELECT id FROM changes WHERE content_hash = ?", [page_hash]):
        return 0
    cid = add_change(
        title=f"Page updated: {source['name']}",
        summary=f"The monitored page {source['url']} has changed since the last poll. Review it for new publications.",
        raw_text=resp.text[:5000],
        source_name=source["name"],
        source_url=source["url"],
        published_at=db.now(),
    )
    # add_change hashes title+summary; store page-content hash instead for move detection
    if cid:
        db.x("UPDATE changes SET content_hash = ? WHERE id = ?", [page_hash, cid])
    return 1 if cid else 0


def poll_all() -> list[dict]:
    """Poll every configured source; returns per-source results."""
    results = []
    for source in db.q("SELECT * FROM sources"):
        new, status = poll_source(source)
        results.append({"name": source["name"], "new": new, "status": status})
    return results
