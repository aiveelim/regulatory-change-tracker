"""One-off: bake real Tier 2 (LLM) assessments into the offline fixture bundle.

Run this ONCE, locally, with a valid OpenAI key. It rebuilds a throwaway DuckDB,
seeds it, inserts every bundled demo change, runs the free Tier 1 matcher to get
the exact candidate controls the app would surface, then calls the real LLM once
per change and writes the schema-validated result into
``data/fixtures/canned_assessments.json`` keyed by ``fixture_key``.

Afterwards the public, keyless deployment serves these as the fixture fallback,
so every workflow state can be demoed at zero API cost and the key never has to
live on the hosted app.

Usage (from the repo root)::

    # key in a gitignored .streamlit/secrets.toml  ->  OPENAI_API_KEY = "sk-..."
    uv run python scripts/generate_canned_assessments.py

    # or an env var, and/or an explicit model
    OPENAI_API_KEY=sk-... RCT_MODEL=openai:gpt-4o uv run python scripts/generate_canned_assessments.py
    uv run python scripts/generate_canned_assessments.py --model openai:gpt-4o

The key is read from the OPENAI_API_KEY env var or .streamlit/secrets.toml only;
it is never printed and never written to any committed file.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# "generic" is not a change; it is the default fallback and must be preserved.
PRESERVE_KEYS = {"generic"}


def load_api_key() -> str | None:
    key = os.environ.get("OPENAI_API_KEY")
    if key:
        return key
    secrets = ROOT / ".streamlit" / "secrets.toml"
    if secrets.exists():
        try:
            import tomllib

            data = tomllib.loads(secrets.read_text(encoding="utf-8"))
            return data.get("OPENAI_API_KEY")
        except Exception:
            return None
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model",
        default=os.environ.get("RCT_MODEL"),
        help="pydantic-ai model string (default: RCT_MODEL env or the app default).",
    )
    args = parser.parse_args()

    key = load_api_key()
    if not key:
        print(
            "ERROR: no OpenAI key found. Put it in a gitignored .streamlit/secrets.toml "
            'as  OPENAI_API_KEY = "sk-..."  or export OPENAI_API_KEY, then re-run.',
            file=sys.stderr,
        )
        return 2
    # Feed the key + model into the same code path the app uses.
    os.environ["OPENAI_API_KEY"] = key
    if args.model:
        os.environ["RCT_MODEL"] = args.model

    from src import assessment, db, matching

    model_used = os.environ.get("RCT_MODEL", assessment.DEFAULT_MODEL)
    print(f"Model: {model_used}")

    # Use a dedicated throwaway DB file so this never contends with a running
    # Streamlit app for the shared data/tracker.duckdb (DuckDB is single-writer).
    db.DB_PATH = db.DATA_DIR / "_canned_gen.duckdb"
    print(f"Rebuilding a clean DuckDB at {db.DB_PATH.name} and seeding reference data ...")
    db.reset()
    db.get_conn()
    db.seed(matching.embed)

    fixtures_path = db.FIXTURES_DIR / "canned_assessments.json"
    existing = json.loads(fixtures_path.read_text(encoding="utf-8"))
    results: dict[str, dict] = {k: existing[k] for k in PRESERVE_KEYS if k in existing}

    # Insert every demo change, keeping only those with a fixture_key (the ones
    # the offline fallback can look up).
    changes: list[tuple[str, str, str]] = []  # (fixture_key, change_id, title)
    for fixture_file in ("fca_demo_changes.json", "us_demo_changes.json"):
        for item in db.load_fixture(fixture_file):
            fk = item.get("fixture_key")
            if not fk:
                continue
            cid = db.q("SELECT id FROM changes WHERE title = ?", [item["title"]])
            if cid:
                change_id = cid[0]["id"]
            else:
                from src.ingestion import add_change

                change_id = add_change(
                    title=item["title"],
                    summary=item["summary"],
                    raw_text=item["raw_text"],
                    source_name=item["source_name"],
                    source_url=item["source_url"],
                    published_at=item["published_at"],
                    fixture_key=fk,
                    jurisdiction=item.get("jurisdiction", "UK"),
                    category=item.get("category"),
                )
            changes.append((fk, change_id, item["title"]))

    total_prompt = total_completion = 0
    for i, (fk, change_id, title) in enumerate(changes, start=1):
        print(f"[{i}/{len(changes)}] {fk}: {title[:70]}")
        matching.score_change(change_id)
        change = db.q("SELECT * FROM changes WHERE id = ?", [change_id])[0]
        candidates = db.q(
            """
            SELECT ac.*, c.code, c.name FROM assessment_controls ac
            JOIN controls c ON c.id = ac.control_id
            JOIN assessments a ON a.id = ac.assessment_id AND a.tier = 'tier1'
            WHERE ac.change_id = ? ORDER BY ac.combined_score DESC
            """,
            [change_id],
        )
        departments = db.q("SELECT * FROM departments")
        result, (pt, ct), call_model = assessment._call_llm(change, candidates, departments)
        total_prompt += pt
        total_completion += ct
        # Bake the real token counts + model alongside the assessment so the
        # offline/fixture path can replay them onto the cost dashboard.
        entry = result.model_dump()
        entry["model"] = call_model
        entry["prompt_tokens"] = pt
        entry["completion_tokens"] = ct
        results[fk] = entry
        print(f"        severity={result.severity} controls={len(result.control_links)} "
              f"gaps={len(result.gaps)} tokens={pt + ct}")

    # Stable key order: real changes first (sorted), fallback keys last.
    ordered = {k: results[k] for k in sorted(k for k in results if k not in PRESERVE_KEYS)}
    for k in PRESERVE_KEYS:
        if k in results:
            ordered[k] = results[k]

    fixtures_path.write_text(
        json.dumps(ordered, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"\nWrote {len(ordered)} entries to {fixtures_path.relative_to(ROOT)} "
        f"({len(ordered) - len(PRESERVE_KEYS & set(ordered))} generated + fallback).\n"
        f"Tokens this run: {total_prompt} prompt + {total_completion} completion "
        f"= {total_prompt + total_completion}."
    )
    print("Done. Commit the updated fixture and deploy with NO key set.")

    # Drop the throwaway DB; the app rebuilds its own on next start.
    db.reset()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
