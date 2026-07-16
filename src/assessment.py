"""Tier 2 assessment: Pydantic AI agent with schema-validated output.

Called only when Tier 1 crosses the relevance threshold or the user asks.
Falls back to canned fixture assessments when no API key is configured, so
the hosted demo always works.
"""

from __future__ import annotations

import os

from pydantic import BaseModel, Field

from . import db

DEFAULT_MODEL = "openai:gpt-5.5"


class ControlLink(BaseModel):
    control_code: str = Field(description="Code of the affected control, e.g. CL-01")
    rationale: str = Field(description="Why this control is affected by the change")


class DepartmentSuggestion(BaseModel):
    department: str = Field(description="Department name exactly as provided in the prompt")
    rationale: str


class GapRecommendation(BaseModel):
    description: str = Field(description="Recommended change/update to workflow, process or tooling")
    effort: str = Field(description="small | medium | large")


class RequiredChange(BaseModel):
    change_type: str = Field(
        description="process | policy | system | control | training | reporting | documentation"
    )
    target: str = Field(
        description="The specific procedure, policy, system, control or document that must change"
    )
    description: str = Field(
        description="The concrete change required to comply with the regulatory update"
    )
    regulatory_reference: str = Field(
        default="",
        description="Rule, sourcebook or paragraph reference in the update driving this change",
    )
    deadline: str = Field(
        default="",
        description="Compliance deadline stated in the regulation for this change, if any",
    )


class Gap(BaseModel):
    category: str = Field(description="process | workflow | tooling | control")
    severity: str = Field(description="low | medium | high | critical")
    requirement: str = Field(description="What the regulation requires")
    current_state: str = Field(description="Assumed/observed current state of the control or process")
    description: str
    required_changes: list[RequiredChange] = Field(
        default_factory=list,
        description="Discrete changes the firm must make because of this regulatory update",
    )
    recommendation: GapRecommendation


class AssessmentResult(BaseModel):
    summary: str = Field(description="Plain-English summary of the change and its impact on the firm")
    severity: str = Field(description="low | medium | high | critical")
    control_links: list[ControlLink]
    departments: list[DepartmentSuggestion]
    gaps: list[Gap]


def get_api_key() -> str | None:
    key = os.environ.get("OPENAI_API_KEY")
    if key:
        return key
    try:
        import streamlit as st

        return st.secrets.get("OPENAI_API_KEY")  # type: ignore[return-value]
    except Exception:
        return None


def llm_available() -> bool:
    return get_api_key() is not None


def _build_prompt(change: dict, candidates: list[dict], departments: list[dict]) -> str:
    ctl_lines = "\n".join(
        f"- {c['code']}: {c['name']} (tier1 score {c['combined_score']:.2f})" for c in candidates
    )
    dep_lines = "\n".join(f"- {d['name']}: {d['compliance_team']}" for d in departments)
    return f"""You are the regulatory change analyst for a UK FCA-regulated
commodities broker and clearer (clearing, agency & execution, market making,
hedging & investment solutions).

Analyse this regulatory update:

TITLE: {change["title"]}
PUBLISHED: {change["published_at"]}
TEXT:
{(change["raw_text"] or change["summary"] or "")[:6000]}

Candidate controls from semantic pre-screening (only link controls from this list):
{ctl_lines}

Departments (use these exact names):
{dep_lines}

Produce: a summary of firm impact; overall severity; which candidate controls are
genuinely affected and why; which departments must act and why; and discrete gap
items (regulation requires vs likely current state) each with a recommended
change/update to workflow, process or tooling and an effort estimate.

For every gap, also enumerate the specific REQUIRED CHANGES the regulatory update
forces on the firm. Each required change must name what has to change (the exact
procedure, policy, system, control, report or document - the target), classify it
(process | policy | system | control | training | reporting | documentation),
describe the concrete change needed to comply, cite the rule/sourcebook or
paragraph reference in the update that drives it, and state the compliance
deadline where the update specifies one. Focus on what is NEW or DIFFERENT
because of this update, not pre-existing obligations the firm already meets."""


def run_tier2(change_id: str, actor: str = "system") -> dict:
    """Run the Tier 2 assessment (LLM or fixture fallback) and persist results."""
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

    if llm_available():
        result, usage, model_used = _call_llm(change, candidates, departments)
        tier = "tier2"
    else:
        result, usage, model_used = _fixture_result(change)
        tier = "fixture"
        if usage != (0, 0):
            # Replay the representative Tier 2 spend captured when this fixture
            # was generated, so the offline demo's cost dashboard (sidebar +
            # ai_usage metric) stays populated without burning a live API call.
            db.x(
                "INSERT INTO ai_usage VALUES (?, ?, ?, ?, ?, ?, 'tier2-assessment')",
                [db.new_id(), db.now(), change_id, model_used, usage[0], usage[1]],
            )

    assessment_id = _persist(change_id, result, tier, model_used, usage, candidates, departments)
    db.audit(actor, "change", change_id, "tier2_assessed", f"tier={tier}, model={model_used}")
    return {"assessment_id": assessment_id, "tier": tier, "result": result}


def _call_llm(change: dict, candidates: list[dict], departments: list[dict]):
    from pydantic_ai import Agent

    model_name = os.environ.get("RCT_MODEL", DEFAULT_MODEL)
    os.environ.setdefault("OPENAI_API_KEY", get_api_key() or "")
    agent = Agent(model_name, output_type=AssessmentResult, retries=2)
    run = agent.run_sync(_build_prompt(change, candidates, departments))
    # pydantic-ai exposes usage as a callable in some versions and a property
    # (RunUsage) in others; support both.
    usage = run.usage() if callable(run.usage) else run.usage
    prompt_tokens = getattr(usage, "input_tokens", 0) or getattr(usage, "request_tokens", 0) or 0
    completion_tokens = getattr(usage, "output_tokens", 0) or getattr(usage, "response_tokens", 0) or 0
    db.x(
        "INSERT INTO ai_usage VALUES (?, ?, ?, ?, ?, ?, 'tier2-assessment')",
        [db.new_id(), db.now(), change["id"], model_name, prompt_tokens, completion_tokens],
    )
    return run.output, (prompt_tokens, completion_tokens), model_name


def _fixture_result(change: dict) -> tuple[AssessmentResult, tuple[int, int], str]:
    """Load the canned assessment for offline demos.

    Returns the parsed result plus the representative (prompt, completion) token
    counts and model name captured when the fixture was generated from a live
    model. Entries without that metadata (e.g. the ``generic`` fallback) report
    zero spend under the ``fixture-fallback`` label.
    """
    canned = db.load_fixture("canned_assessments.json")
    data = canned.get(change.get("fixture_key") or "", None) or canned["generic"]
    result = AssessmentResult.model_validate(data)
    prompt = int(data.get("prompt_tokens") or 0)
    completion = int(data.get("completion_tokens") or 0)
    model = data.get("model") or "fixture-fallback"
    return result, (prompt, completion), model


def _persist(
    change_id: str,
    result: AssessmentResult,
    tier: str,
    model_used: str,
    usage: tuple[int, int],
    tier1_candidates: list[dict],
    departments: list[dict],
) -> str:
    with db.tx():
        # Replace the previous tier2/fixture assessment and its *suggested*
        # links; human-reviewed (confirmed/rejected) links are preserved.
        old = db.q(
            "SELECT id FROM assessments WHERE change_id = ? AND tier IN ('tier2','fixture')",
            [change_id],
        )
        for o in old:
            db.x(
                "DELETE FROM assessment_controls WHERE assessment_id = ? AND status = 'suggested'",
                [o["id"]],
            )
            db.x("DELETE FROM assessments WHERE id = ?", [o["id"]])
        db.x("DELETE FROM alignments WHERE change_id = ? AND status = 'suggested'", [change_id])
        db.x(
            "DELETE FROM recommendations WHERE change_id = ? AND status = 'proposed'", [change_id]
        )
        db.x(
            "DELETE FROM gaps WHERE change_id = ? AND id NOT IN (SELECT gap_id FROM recommendations WHERE change_id = ? AND status != 'proposed')",
            [change_id, change_id],
        )
        db.x(
            "DELETE FROM required_changes WHERE change_id = ? AND gap_id NOT IN (SELECT id FROM gaps WHERE change_id = ?)",
            [change_id, change_id],
        )

        assessment_id = db.new_id()
        db.x(
            "INSERT INTO assessments VALUES (?, ?, ?, ?, ?, ?, ?, ?, FALSE, ?)",
            [
                assessment_id,
                change_id,
                result.summary,
                result.severity,
                tier,
                model_used,
                usage[0],
                usage[1],
                db.now(),
            ],
        )
        # Re-home reviewed links whose assessment row was just deleted.
        db.x(
            """UPDATE assessment_controls SET assessment_id = ? WHERE change_id = ?
               AND assessment_id NOT IN (SELECT id FROM assessments WHERE change_id = ?)""",
            [assessment_id, change_id, change_id],
        )

        # Upsert LLM control links: never duplicate a control already linked
        # (tier1 suggestion or human-reviewed row).
        existing = {
            r["control_id"]: r
            for r in db.q("SELECT * FROM assessment_controls WHERE change_id = ?", [change_id])
        }
        code_to_candidate = {c["code"]: c for c in tier1_candidates}
        for link in result.control_links:
            cand = code_to_candidate.get(link.control_code)
            if cand is None:
                row = db.q("SELECT id, code FROM controls WHERE code = ?", [link.control_code])
                if not row:
                    continue
                control_id, t1, boost, comb = row[0]["id"], None, None, None
            else:
                control_id = cand["control_id"]
                t1, boost, comb = cand["tier1_score"], cand["rule_boost"], cand["combined_score"]
            prior = existing.get(control_id)
            if prior is not None:
                if prior["status"] == "suggested":
                    db.x(
                        "UPDATE assessment_controls SET assessment_id = ?, rationale = ? WHERE id = ?",
                        [assessment_id, link.rationale, prior["id"]],
                    )
                continue  # reviewed rows keep the human decision untouched
            db.x(
                "INSERT INTO assessment_controls VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'suggested')",
                [db.new_id(), assessment_id, change_id, control_id, t1, boost, comb, link.rationale],
            )

        # Suggest departments the change doesn't already have (any status).
        aligned = {
            a["department_id"]
            for a in db.q("SELECT department_id FROM alignments WHERE change_id = ?", [change_id])
        }
        name_to_dep = {d["name"]: d for d in departments}
        for sug in result.departments:
            dep = name_to_dep.get(sug.department)
            if dep is None or dep["id"] in aligned:
                continue
            db.x(
                "INSERT INTO alignments VALUES (?, ?, ?, ?, ?, 'suggested')",
                [db.new_id(), change_id, dep["id"], 0.9, sug.rationale],
            )

        for gap in result.gaps:
            gap_id = db.new_id()
            db.x(
                "INSERT INTO gaps VALUES (?, ?, NULL, ?, ?, ?, ?, ?, 'open')",
                [
                    gap_id,
                    change_id,
                    gap.category,
                    gap.severity,
                    gap.requirement,
                    gap.current_state,
                    gap.description,
                ],
            )
            for rc in gap.required_changes:
                db.x(
                    "INSERT INTO required_changes VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    [
                        db.new_id(),
                        gap_id,
                        change_id,
                        rc.change_type,
                        rc.target,
                        rc.description,
                        rc.regulatory_reference or None,
                        rc.deadline or None,
                    ],
                )
            db.x(
                "INSERT INTO recommendations VALUES (?, ?, ?, ?, ?, 'proposed', NULL)",
                [db.new_id(), gap_id, change_id, gap.recommendation.description, gap.recommendation.effort],
            )

        db.x("UPDATE changes SET priority = ? WHERE id = ?", [result.severity, change_id])
    return assessment_id
