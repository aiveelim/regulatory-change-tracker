"""DuckDB schema, repository helpers and seed/reset logic.

The database file is ephemeral by design (Streamlit Community Cloud storage is
wiped on cold start), so the schema is created and seeded from fixtures
whenever the file is missing or empty. Embeddings are stored as fixed-size
FLOAT[N] arrays and ranked natively with array_cosine_distance.
"""

from __future__ import annotations

import json
import threading
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
FIXTURES_DIR = DATA_DIR / "fixtures"
DB_PATH = DATA_DIR / "tracker.duckdb"

EMBED_DIM = 256  # minishlab/potion-base-8M output dimension

# RLock so q()/x() can be called from inside a tx() block on the same thread.
_lock = threading.RLock()
_conn: duckdb.DuckDBPyConnection | None = None

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS sources (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    url TEXT NOT NULL,
    source_type TEXT NOT NULL,          -- rss | json_api | page
    jurisdiction TEXT DEFAULT 'UK',     -- UK | US
    category TEXT,                      -- rule_filing | disciplinary | notice | news
    config TEXT,                        -- JSON parser settings for json_api sources
    last_checked TIMESTAMP,
    last_status TEXT
);

CREATE TABLE IF NOT EXISTS departments (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    function_type TEXT NOT NULL,        -- segment | support
    head TEXT NOT NULL,
    compliance_team TEXT NOT NULL,
    keywords TEXT NOT NULL,             -- comma separated
    embedding FLOAT[{EMBED_DIM}]
);

CREATE TABLE IF NOT EXISTS controls (
    id TEXT PRIMARY KEY,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    owner TEXT NOT NULL,
    department_id TEXT NOT NULL,
    sourcebooks TEXT NOT NULL,          -- comma separated (CASS, MAR, ...)
    keywords TEXT NOT NULL,
    embedding FLOAT[{EMBED_DIM}]
);

CREATE TABLE IF NOT EXISTS changes (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    summary TEXT,
    source_name TEXT,
    source_url TEXT,
    published_at TIMESTAMP,
    raw_text TEXT,
    content_hash TEXT UNIQUE,
    status TEXT NOT NULL DEFAULT 'new', -- new|relevant|assessing|reviewing|in_progress|closed|not_applicable
    priority TEXT,                      -- low|medium|high|critical
    jurisdiction TEXT DEFAULT 'UK',     -- UK | US
    category TEXT,                      -- rule_filing | disciplinary | notice | news
    fixture_key TEXT,                   -- links to canned assessment for offline demo
    created_at TIMESTAMP,
    embedding FLOAT[{EMBED_DIM}]
);

CREATE TABLE IF NOT EXISTS assessments (
    id TEXT PRIMARY KEY,
    change_id TEXT NOT NULL,
    summary TEXT,
    severity TEXT,                      -- low|medium|high|critical
    tier TEXT NOT NULL,                 -- tier1 | tier2 | fixture
    model_used TEXT,
    prompt_tokens INTEGER DEFAULT 0,
    completion_tokens INTEGER DEFAULT 0,
    human_edited BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS assessment_controls (
    id TEXT PRIMARY KEY,
    assessment_id TEXT NOT NULL,
    change_id TEXT NOT NULL,
    control_id TEXT NOT NULL,
    tier1_score DOUBLE,
    rule_boost DOUBLE,
    combined_score DOUBLE,
    rationale TEXT,
    status TEXT NOT NULL DEFAULT 'suggested'  -- suggested|confirmed|rejected
);

CREATE TABLE IF NOT EXISTS alignments (
    id TEXT PRIMARY KEY,
    change_id TEXT NOT NULL,
    department_id TEXT NOT NULL,
    confidence DOUBLE,
    rationale TEXT,
    status TEXT NOT NULL DEFAULT 'suggested'  -- suggested|confirmed|rejected
);

CREATE TABLE IF NOT EXISTS gaps (
    id TEXT PRIMARY KEY,
    change_id TEXT NOT NULL,
    department_id TEXT,
    category TEXT NOT NULL,             -- process|workflow|tooling|control
    severity TEXT NOT NULL,             -- low|medium|high|critical
    requirement TEXT NOT NULL,          -- what the regulation requires
    current_state TEXT,                 -- current control/process state
    description TEXT,
    status TEXT NOT NULL DEFAULT 'open' -- open|closed
);

CREATE TABLE IF NOT EXISTS required_changes (
    id TEXT PRIMARY KEY,
    gap_id TEXT NOT NULL,
    change_id TEXT NOT NULL,
    change_type TEXT NOT NULL,          -- process|policy|system|control|training|reporting|documentation
    target TEXT NOT NULL,               -- the procedure/policy/system/document/control that must change
    description TEXT NOT NULL,          -- the concrete change required to comply
    regulatory_reference TEXT,          -- rule/sourcebook reference driving the change
    deadline TEXT                       -- compliance deadline stated in the regulation, if any
);

CREATE TABLE IF NOT EXISTS recommendations (
    id TEXT PRIMARY KEY,
    gap_id TEXT NOT NULL,
    change_id TEXT NOT NULL,
    description TEXT NOT NULL,
    effort TEXT,                        -- small|medium|large
    status TEXT NOT NULL DEFAULT 'proposed', -- proposed|converted|rejected
    reject_reason TEXT
);

CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    change_id TEXT NOT NULL,
    gap_id TEXT,
    recommendation_id TEXT,
    title TEXT NOT NULL,
    description TEXT,
    owner TEXT,
    department_id TEXT,
    due_date DATE,
    status TEXT NOT NULL DEFAULT 'open', -- open|in_progress|blocked|done|waived
    waive_reason TEXT,
    evidence TEXT,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_events (
    id TEXT PRIMARY KEY,
    ts TIMESTAMP,
    actor TEXT,
    entity_type TEXT,
    entity_id TEXT,
    action TEXT,
    detail TEXT
);

CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    ts TIMESTAMP,
    department TEXT,
    compliance_team TEXT,
    message TEXT,
    change_id TEXT,
    read BOOLEAN DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS ai_usage (
    id TEXT PRIMARY KEY,
    ts TIMESTAMP,
    change_id TEXT,
    model TEXT,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    purpose TEXT
);

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT,
    role TEXT,                              -- assigned persona (NULL until confirmed)
    requested_role TEXT,                    -- persona requested at sign-up
    status TEXT NOT NULL DEFAULT 'pending', -- pending | active | suspended
    created_at TIMESTAMP,
    confirmed_by TEXT,                      -- IT Owner (or Super User) who confirmed
    confirmed_at TIMESTAMP,
    note TEXT
);
"""


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def get_conn() -> duckdb.DuckDBPyConnection:
    global _conn
    with _lock:
        if _conn is None:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            _conn = duckdb.connect(str(DB_PATH))
            _conn.execute(SCHEMA)
    return _conn


def q(sql: str, params: list | tuple = ()) -> list[dict[str, Any]]:
    """Run a query and return rows as dicts."""
    conn = get_conn()
    with _lock:
        cur = conn.execute(sql, list(params))
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row, strict=False)) for row in cur.fetchall()]


def x(sql: str, params: list | tuple = ()) -> None:
    """Run a write statement."""
    conn = get_conn()
    with _lock:
        conn.execute(sql, list(params))


@contextmanager
def tx():
    """Run a group of statements atomically.

    Holds the connection lock for the duration, so nested q()/x() calls from
    the same thread join the transaction and other threads wait.
    """
    conn = get_conn()
    with _lock:
        conn.execute("BEGIN TRANSACTION")
        try:
            yield
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise


def audit(actor: str, entity_type: str, entity_id: str, action: str, detail: str = "") -> None:
    x(
        "INSERT INTO audit_events VALUES (?, ?, ?, ?, ?, ?, ?)",
        [new_id(), now(), actor, entity_type, entity_id, action, detail],
    )


def notify(department: str, compliance_team: str, message: str, change_id: str) -> None:
    x(
        "INSERT INTO notifications VALUES (?, ?, ?, ?, ?, ?, FALSE)",
        [new_id(), now(), department, compliance_team, message, change_id],
    )


def load_fixture(name: str) -> Any:
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


def is_seeded() -> bool:
    return q("SELECT count(*) AS n FROM departments")[0]["n"] > 0


def seed(embed_fn) -> None:
    """Seed sources, departments, controls and fixture changes.

    embed_fn: callable(list[str]) -> list[list[float]] used to compute
    embeddings at seed time (injected to keep db.py model-free).
    """
    with _lock:
        # Re-check under the lock so concurrent bootstraps cannot double-seed.
        if is_seeded():
            return
        _seed_locked(embed_fn)


def _seed_locked(embed_fn) -> None:
    for s in load_fixture("sources.json"):
        x(
            "INSERT INTO sources VALUES (?, ?, ?, ?, ?, ?, ?, NULL, NULL)",
            [
                new_id(),
                s["name"],
                s["url"],
                s["source_type"],
                s.get("jurisdiction", "UK"),
                s.get("category"),
                json.dumps(s["config"]) if s.get("config") else None,
            ],
        )

    departments = load_fixture("departments.json")
    dep_texts = [f"{d['name']}. {d['profile']} Keywords: {d['keywords']}" for d in departments]
    dep_embs = embed_fn(dep_texts)
    dep_ids: dict[str, str] = {}
    for d, emb in zip(departments, dep_embs, strict=True):
        did = new_id()
        dep_ids[d["name"]] = did
        x(
            "INSERT INTO departments VALUES (?, ?, ?, ?, ?, ?, ?)",
            [did, d["name"], d["function_type"], d["head"], d["compliance_team"], d["keywords"], emb],
        )

    controls = load_fixture("controls.json")
    ctl_texts = [
        f"{c['name']}. {c['description']} Sourcebooks: {c['sourcebooks']}. Keywords: {c['keywords']}"
        for c in controls
    ]
    ctl_embs = embed_fn(ctl_texts)
    for c, emb in zip(controls, ctl_embs, strict=True):
        x(
            "INSERT INTO controls VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                new_id(),
                c["code"],
                c["name"],
                c["description"],
                c["owner"],
                dep_ids[c["department"]],
                c["sourcebooks"],
                c["keywords"],
                emb,
            ],
        )

    for u in load_fixture("users.json"):
        confirmed = u.get("status") == "active"
        x(
            """INSERT INTO users
               (id, name, email, role, requested_role, status, created_at, confirmed_by, confirmed_at, note)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                new_id(),
                u["name"],
                u.get("email"),
                u.get("role") if confirmed else None,
                u.get("requested_role") or u.get("role"),
                u.get("status", "pending"),
                now(),
                "system (seed)" if confirmed else None,
                now() if confirmed else None,
                u.get("note"),
            ],
        )

    audit("system", "database", "seed", "seeded",
          "Departments, controls, sources and users seeded from fixtures")


def seed_users_if_empty() -> None:
    """Seed the users directory from fixtures if empty.

    The users table was added after the original schema, so a database seeded by
    an earlier version has the (empty) table but no demo users. This backfills it
    without requiring a full database reset.
    """
    with _lock:
        if q("SELECT count(*) AS n FROM users")[0]["n"] > 0:
            return
        for u in load_fixture("users.json"):
            confirmed = u.get("status") == "active"
            x(
                """INSERT INTO users
                   (id, name, email, role, requested_role, status, created_at, confirmed_by, confirmed_at, note)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    new_id(),
                    u["name"],
                    u.get("email"),
                    u.get("role") if confirmed else None,
                    u.get("requested_role") or u.get("role"),
                    u.get("status", "pending"),
                    now(),
                    "system (seed)" if confirmed else None,
                    now() if confirmed else None,
                    u.get("note"),
                ],
            )


def reset() -> None:
    """Drop everything and let the next get_conn()/seed() rebuild."""
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
            _conn = None
    if DB_PATH.exists():
        DB_PATH.unlink()
