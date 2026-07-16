"""Regulatory source polling: RSS + JSON APIs + page fetch, content-hash dedupe, manual entry.

Covers FCA feeds plus US/exchange venues (CFTC, NFA, LME, CME, ICE). Structured
listing endpoints (`json_api`) are configured per source in
data/fixtures/sources.json, so new venues rarely need code changes.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import UTC, datetime, timedelta

import httpx

from . import db

# Generous read timeout with a shorter connect budget: polls run from Streamlit
# Community Cloud's US datacenter to UK/US regulator and exchange endpoints, where
# cross-Atlantic round-trips and WAF challenge pages are slower than on a local run.
FETCH_TIMEOUT = httpx.Timeout(20.0, connect=10.0)

# Some venues (notably CME's Akamai-fronted ssfajax endpoint and the LME/ICE member
# notice APIs) reject non-browser clients with HTTP 403. A realistic User-Agent plus
# client-hints (sec-ch-ua) and coherent Sec-Fetch-* metadata are enough to pass those
# edge bot checks. The exact metadata must match how a browser would actually issue
# the request, otherwise WAFs on datacenter IPs (e.g. Cloudflare in front of the FCA
# feeds) flag the inconsistency and 403 the request even though it works from a
# residential IP. So header shape is chosen per request kind below.
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)
SEC_CH_UA = '"Chromium";v="125", "Not.A/Brand";v="24", "Google Chrome";v="125"'
ACCEPT_JSON = "application/json, text/javascript, */*; q=0.01"
ACCEPT_FEED = "application/rss+xml, application/xml, text/xml, */*; q=0.1"
ACCEPT_HTML = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"


def _browser_headers(url: str, accept: str = ACCEPT_JSON) -> dict[str, str]:
    """Build browser-like request headers whose Sec-Fetch metadata matches the fetch kind.

    JSON listing endpoints (CME/LME/ICE app APIs, Federal Register) are fetched the
    way a page issues an in-page XHR: same-origin `Referer`, `X-Requested-With` and
    cors/same-origin Sec-Fetch. RSS feeds and monitored pages are top-level document
    fetches, so they get navigate/none Sec-Fetch and no XHR/Referer headers. Sending
    XHR framing on a plain feed request is what trips WAF bot checks on cloud IPs.
    """
    headers = {
        "User-Agent": BROWSER_UA,
        "Accept": accept,
        "Accept-Language": "en-US,en;q=0.9",
        "sec-ch-ua": SEC_CH_UA,
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
    }
    if accept == ACCEPT_JSON:
        root = "https://" + url.split("/")[2] + "/"
        headers.update({
            "Referer": root,
            "X-Requested-With": "XMLHttpRequest",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
        })
    else:
        headers.update({
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Upgrade-Insecure-Requests": "1",
        })
    return headers


# Statuses worth a retry: transient bot-challenge / rate-limit / gateway blips.
_RETRY_STATUSES = {403, 408, 429, 500, 502, 503, 504}


def _fetch(url: str, method: str = "GET", accept: str = ACCEPT_JSON, attempts: int = 3) -> httpx.Response:
    """GET/POST with browser headers, retrying transient bot/rate-limit responses.

    Live regulator and exchange endpoints (FCA, NFA, LME, CME) intermittently
    answer an otherwise-valid request with 403/429/5xx under load or edge bot
    checks. A couple of backed-off retries turn those transient blips into a
    clean poll instead of a surfaced error.
    """
    last_exc: Exception | None = None
    for attempt in range(attempts):
        try:
            resp = httpx.request(
                method, url, timeout=FETCH_TIMEOUT,
                headers=_browser_headers(url, accept), follow_redirects=True,
            )
            if resp.status_code in _RETRY_STATUSES and attempt < attempts - 1:
                time.sleep(1.0 + attempt)
                continue
            resp.raise_for_status()
            return resp
        except httpx.HTTPStatusError as exc:
            last_exc = exc
            if exc.response.status_code in _RETRY_STATUSES and attempt < attempts - 1:
                time.sleep(1.0 + attempt)
                continue
            raise
        except httpx.TransportError as exc:  # timeouts, DNS, connection resets
            last_exc = exc
            if attempt < attempts - 1:
                time.sleep(1.0 + attempt)
                continue
            raise
    if last_exc:  # pragma: no cover - loop always returns or raises above
        raise last_exc
    raise RuntimeError(f"fetch failed without response: {url}")

# Words that mark an individual notice as disciplinary regardless of source default.
DISCIPLINARY_MARKERS = ("disciplin", "enforcement", "sanction", "summary action", "summary fine")

_DATE_FORMATS = ("%Y-%m-%d", "%d %b %Y", "%b %d %Y", "%b %d, %Y")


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
    jurisdiction: str = "UK",
    category: str | None = None,
) -> str | None:
    """Insert a change if its content hash is new. Returns change id or None if duplicate."""
    h = content_hash(title, summary or "", raw_text or "", source_url or "")
    if db.q("SELECT id FROM changes WHERE content_hash = ?", [h]):
        return None
    change_id = db.new_id()
    db.x(
        """INSERT INTO changes (id, title, summary, source_name, source_url, published_at,
           raw_text, content_hash, status, priority, jurisdiction, category, fixture_key, created_at, embedding)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'new', NULL, ?, ?, ?, ?, NULL)""",
        [
            change_id,
            title,
            summary,
            source_name,
            source_url,
            published_at,
            raw_text,
            h,
            jurisdiction,
            category,
            fixture_key,
            db.now(),
        ],
    )
    db.audit(actor, "change", change_id, "created", f"from {source_name}")
    return change_id


def load_demo_fixtures(actor: str = "system") -> int:
    """Load bundled fixture items and advance any with a `demo` lifecycle target.

    Idempotent thanks to content-hash dedupe: only newly inserted rows are scored
    and advanced into pre-canned stages.
    """
    from . import demo as demo_seed
    from . import matching

    added = 0
    new_items: list[tuple[str, dict]] = []
    for fixture_file in ("fca_demo_changes.json", "us_demo_changes.json"):
        for item in db.load_fixture(fixture_file):
            cid = add_change(
                title=item["title"],
                summary=item["summary"],
                raw_text=item["raw_text"],
                source_name=item["source_name"],
                source_url=item["source_url"],
                published_at=item["published_at"],
                fixture_key=item.get("fixture_key"),
                actor=actor,
                jurisdiction=item.get("jurisdiction", "UK"),
                category=item.get("category"),
            )
            if cid:
                added += 1
                new_items.append((cid, item))

    for cid, item in new_items:
        demo_cfg = item.get("demo")
        if demo_cfg and (demo_cfg.get("status") or "new") != "new":
            demo_seed.advance_demo_change(cid, demo_cfg)
        else:
            matching.score_change(cid)
    return added


def _describe_error(exc: Exception) -> str:
    """Compact, human-readable reason for a failed poll.

    Names the HTTP status (e.g. `HTTP 403`) or `timeout` so a hosted operator can
    tell a datacenter-IP bot block apart from a transient blip at a glance, instead
    of only seeing the raw exception class name.
    """
    if isinstance(exc, httpx.HTTPStatusError):
        return f"HTTP {exc.response.status_code}"
    if isinstance(exc, httpx.TimeoutException):
        return "timeout"
    if isinstance(exc, httpx.TransportError):
        return "connection failed"
    return type(exc).__name__


def poll_source(source: dict, limit: int = 10) -> tuple[int, str]:
    """Poll one source. Returns (new_items, status)."""
    try:
        if source["source_type"] == "rss":
            new = _poll_rss(source, limit)
        elif source["source_type"] == "json_api":
            new = _poll_json_api(source, limit=25)
        else:
            new = _poll_page(source)
        status = "ok"
    except Exception as exc:  # network blocked / feed down: demo still works via fixtures
        new, status = 0, f"error: {_describe_error(exc)}"
    db.x(
        "UPDATE sources SET last_checked = ?, last_status = ? WHERE id = ?",
        [db.now(), status, source["id"]],
    )
    return new, status


def _poll_rss(source: dict, limit: int) -> int:
    import feedparser

    resp = _fetch(source["url"], accept=ACCEPT_FEED)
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
            jurisdiction=source.get("jurisdiction") or "UK",
            category=_categorise(source.get("category"), title, summary, link),
        )
        if cid:
            added += 1
    return added


def _substitute_placeholders(url: str) -> str:
    """Fill rolling {year}/{from_date}/{to_date} tokens in configured endpoint URLs."""
    today = datetime.now(UTC).date()
    return (
        url.replace("{year}", str(today.year))
        .replace("{from_date}", (today - timedelta(days=365)).isoformat())
        .replace("{to_date}", (today + timedelta(days=30)).isoformat())
    )


def _parse_date(value: str | None):
    if not value:
        return None
    text = value.strip()
    # Listing rows like "Notice & Effective Date: Jul 15, 2026" - pull the first date out.
    match = re.search(r"[A-Z][a-z]{2}\s+\d{1,2},?\s+\d{4}|\d{1,2}\s+[A-Z][a-z]{2}\s+\d{4}|\d{4}-\d{2}-\d{2}", text)
    if match:
        text = match.group(0)
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _categorise(default: str | None, *texts) -> str | None:
    """Per-item category: flag disciplinary items even on mixed notice feeds."""
    if default == "disciplinary":
        return default
    for text in texts:
        if isinstance(text, list):
            text = " ".join(str(t) for t in text)
        if text and any(marker in str(text).lower() for marker in DISCIPLINARY_MARKERS):
            return "disciplinary"
    return default


def _extract_html_item(item: dict, html_cfg: dict) -> dict:
    """Pull title/date/category out of an embedded HTML blob (CME notice search rows)."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(item.get(html_cfg["html_key"], ""), "html.parser")
    title_el = soup.select_one(html_cfg["title_selector"])
    date_el = soup.select_one(html_cfg["date_selector"])
    category_el = soup.select_one(html_cfg.get("category_selector", "")) if html_cfg.get("category_selector") else None
    return {
        "title": title_el.get_text(strip=True) if title_el else "",
        "date": date_el.get_text(" ", strip=True) if date_el else "",
        "category": category_el.get_text(strip=True) if category_el else "",
    }


def _poll_json_api(source: dict, limit: int = 25) -> int:
    """Poll a structured JSON listing endpoint; one change per listed notice/filing."""
    cfg = source.get("config") or {}
    if isinstance(cfg, str):
        cfg = json.loads(cfg)
    url = _substitute_placeholders(source["url"])
    method = cfg.get("method", "GET").upper()
    resp = _fetch(url, method=method)
    payload = resp.json()

    items = payload
    for part in cfg.get("items_path", "").split("."):
        if part:
            items = items.get(part, [])
    if not isinstance(items, list):
        raise ValueError("items_path did not resolve to a list")

    added = 0
    for item in items[:limit]:
        link = str(item.get(cfg.get("url_key", "url"), "") or "")
        if link and not link.startswith("http"):
            link = cfg.get("base_url", "") + link
        if "html_item" in cfg:
            parsed = _extract_html_item(item, cfg["html_item"])
            title = parsed["title"]
            summary = ""
            published = _parse_date(parsed["date"])
            item_category = parsed["category"]
        else:
            title = str(item.get(cfg.get("title_key", "title"), "") or "").strip()
            summary = str(item.get(cfg.get("summary_key", ""), "") or "").strip()
            published = _parse_date(str(item.get(cfg.get("date_key", ""), "") or ""))
            item_category = item.get(cfg.get("category_key", ""), "")
        if not title:
            continue
        cid = add_change(
            title=title,
            summary=summary[:2000],
            raw_text=summary or title,
            source_name=source["name"],
            source_url=link or source["url"],
            published_at=published,
            jurisdiction=source.get("jurisdiction") or "UK",
            category=_categorise(source.get("category"), item_category, title, link),
        )
        if cid:
            added += 1
    return added


def _poll_page(source: dict) -> int:
    """Hash a listing page; register a change marker when its content moves."""
    resp = _fetch(source["url"], accept=ACCEPT_HTML)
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
        jurisdiction=source.get("jurisdiction") or "UK",
        category=source.get("category"),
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
