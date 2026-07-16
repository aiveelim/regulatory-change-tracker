"""Content-hash dedupe, fixture loading, and json_api listing parsers."""

import json
from datetime import datetime
from pathlib import Path

import httpx

from src import db, ingestion

FIXTURES = Path(__file__).parent / "fixtures"


def test_content_hash_deterministic():
    assert ingestion.content_hash("a", "b") == ingestion.content_hash("a", "b")
    assert ingestion.content_hash("a", "b") != ingestion.content_hash("a", "c")


def test_add_change_dedupes_identical(seeded_db):
    first = ingestion.add_change("T", "S", "R", "src", "https://x", db.now())
    second = ingestion.add_change("T", "S", "R", "src", "https://x", db.now())
    assert first is not None
    assert second is None


def test_add_change_different_raw_text_is_new(seeded_db):
    first = ingestion.add_change("T", "S", "raw one", "src", "https://x", db.now())
    second = ingestion.add_change("T", "S", "raw two", "src", "https://x", db.now())
    assert first is not None
    assert second is not None
    assert first != second


def test_add_change_stores_jurisdiction_and_category(seeded_db):
    cid = ingestion.add_change(
        "US change",
        "S",
        "R",
        "CFTC",
        "https://x",
        db.now(),
        jurisdiction="US",
        category="rule_filing",
    )
    row = db.q("SELECT jurisdiction, category FROM changes WHERE id = ?", [cid])[0]
    assert row["jurisdiction"] == "US"
    assert row["category"] == "rule_filing"


def test_demo_fixtures_idempotent(seeded_db):
    assert ingestion.load_demo_fixtures() > 0
    assert ingestion.load_demo_fixtures() == 0


def test_demo_fixtures_include_us_and_exchange_items(seeded_db):
    ingestion.load_demo_fixtures()
    rows = db.q("SELECT DISTINCT jurisdiction FROM changes")
    assert {r["jurisdiction"] for r in rows} == {"UK", "US"}
    disciplinary = db.q("SELECT count(*) AS n FROM changes WHERE category = 'disciplinary'")[0]["n"]
    assert disciplinary >= 1


def test_demo_fixtures_cover_every_lifecycle_stage(seeded_db):
    ingestion.load_demo_fixtures()
    statuses = {r["status"] for r in db.q("SELECT DISTINCT status FROM changes")}
    assert statuses == {
        "new",
        "relevant",
        "assessing",
        "reviewing",
        "in_progress",
        "closed",
        "not_applicable",
    }


def test_demo_fixtures_cover_task_and_recommendation_permutations(seeded_db):
    ingestion.load_demo_fixtures()
    task_statuses = {r["status"] for r in db.q("SELECT DISTINCT status FROM tasks")}
    assert task_statuses == {"open", "in_progress", "blocked", "done", "waived"}

    rec_statuses = {r["status"] for r in db.q("SELECT DISTINCT status FROM recommendations")}
    assert "proposed" in rec_statuses
    assert "converted" in rec_statuses
    assert "rejected" in rec_statuses

    control_statuses = {r["status"] for r in db.q("SELECT DISTINCT status FROM assessment_controls")}
    assert {"suggested", "confirmed", "rejected"} <= control_statuses or {
        "confirmed",
        "rejected",
    } <= control_statuses

    severities = {r["severity"] for r in db.q("SELECT DISTINCT severity FROM assessments WHERE tier != 'tier1'")}
    assert "critical" in severities
    assert "high" in severities
    assert "medium" in severities


def _source_fixture(name: str) -> dict:
    source = next(s for s in db.load_fixture("sources.json") if s["name"] == name)
    return {**source, "id": "test-" + name, "config": json.dumps(source["config"])}


def _mock_json_response(monkeypatch, fixture_file: str, expect_method: str = "GET"):
    payload = (FIXTURES / fixture_file).read_text(encoding="utf-8")

    def fake_request(method, url, **kwargs):
        assert method == expect_method
        return httpx.Response(200, text=payload, request=httpx.Request(method, url))

    monkeypatch.setattr(ingestion.httpx, "request", fake_request)


def test_poll_json_api_lme_notices(seeded_db, monkeypatch):
    _mock_json_response(monkeypatch, "lme_notices.json")
    source = _source_fixture("LME Notices")
    added = ingestion._poll_json_api(source)
    assert added == 3

    rows = db.q(
        "SELECT * FROM changes WHERE source_name = 'LME Notices' ORDER BY published_at DESC"
    )
    assert rows[0]["title"] == "26 030 LME Clear Margin Parameters July 26 v1"
    assert rows[0]["jurisdiction"] == "UK"
    assert rows[0]["published_at"] == datetime(2026, 7, 15)
    by_title = {r["title"]: r for r in rows}
    assert (
        by_title["26 184 Membership Disciplinary Fixed Penalties for Fixed Penalty Offences"][
            "category"
        ]
        == "disciplinary"
    )
    assert by_title["26 183 Warehouses Additionally Listed for Copper"]["category"] == "notice"

    # Re-poll is a no-op thanks to content-hash dedupe.
    assert ingestion._poll_json_api(source) == 0


def test_poll_json_api_ice_disciplinary_uses_post(seeded_db, monkeypatch):
    _mock_json_response(monkeypatch, "ice_disciplinary.json", expect_method="POST")
    source = _source_fixture("ICE Futures US Disciplinary Notices")
    added = ingestion._poll_json_api(source)
    assert added == 3

    rows = db.q("SELECT * FROM changes WHERE source_name = 'ICE Futures US Disciplinary Notices'")
    by_title = {r["title"]: r for r in rows}
    fine = by_title["Summary Fine Issued to Two Sigma Investments LP"]
    assert fine["category"] == "disciplinary"
    assert fine["jurisdiction"] == "US"
    assert fine["published_at"] == datetime(2026, 6, 18)
    assert fine["source_url"].endswith("Two_Sigma_Investments_LP_20260618.pdf")


def test_poll_json_api_cme_html_items(seeded_db, monkeypatch):
    _mock_json_response(monkeypatch, "cme_notices.json")
    source = _source_fixture("CME Market Regulation Notices")
    added = ingestion._poll_json_api(source)
    assert added == 3

    rows = db.q("SELECT * FROM changes WHERE source_name = 'CME Market Regulation Notices'")
    by_url = {r["source_url"]: r for r in rows}
    reg = by_url["https://www.cmegroup.com/notices/market-regulation/2026/07/mkr07-15-26b.html"]
    assert reg["title"] == "Regularity Approval for Aluminum, Copper, Lead, and Zinc"
    assert reg["category"] == "rule_filing"
    assert reg["published_at"] == datetime(2026, 7, 15)
    disc = by_url["https://www.cmegroup.com/notices/disciplinary/2026/03/cbot-rsrh-33909297.html"]
    assert disc["category"] == "disciplinary"  # flagged by URL/title markers


def test_poll_json_api_federal_register(seeded_db, monkeypatch):
    _mock_json_response(monkeypatch, "federal_register_rules.json")
    source = _source_fixture("CFTC Federal Register Final Rules")
    added = ingestion._poll_json_api(source)
    assert added == 2

    rows = db.q("SELECT * FROM changes WHERE source_name = 'CFTC Federal Register Final Rules'")
    margin = next(r for r in rows if "Margin Requirements" in r["title"])
    assert margin["jurisdiction"] == "US"
    assert margin["category"] == "rule_filing"
    assert margin["summary"].startswith("The Commodity Futures Trading Commission")
    assert margin["published_at"] == datetime(2026, 7, 13)


def test_substitute_placeholders_rolls_dates():
    url = "https://x/{year}/a.{from_date}.{to_date}.json"
    resolved = ingestion._substitute_placeholders(url)
    assert "{" not in resolved
    assert str(datetime.now().year) in resolved


def test_parse_date_formats():
    assert ingestion._parse_date("15 Jul 2026") == datetime(2026, 7, 15)
    assert ingestion._parse_date("Jun 18 2026") == datetime(2026, 6, 18)
    assert ingestion._parse_date("2026-07-13") == datetime(2026, 7, 13)
    assert ingestion._parse_date("Notice & Effective Date: Jul 15, 2026") == datetime(2026, 7, 15)
    assert ingestion._parse_date("no date here") is None
