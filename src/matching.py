"""Tier 1 matching: Model2Vec static embeddings + DuckDB cosine ranking + rule boosts.

Zero-API-cost semantic scoring that runs on every change. Produces candidate
control links, an overall applicability score and a heuristic severity, and
gates whether the Tier 2 LLM is worth calling.
"""

from __future__ import annotations

import re
from functools import lru_cache

from . import db

MODEL_NAME = "minishlab/potion-base-8M"

# Regex tag -> (boost, keywords surfaced in the UI). Domain terms typical of
# UK FCA plus US CFTC/NFA supervision and LME/CME/ICE exchange rules for a
# commodities broker/clearer.
RULE_TAGS: dict[str, tuple[float, str]] = {
    r"client money|client asset|CASS\b|acknowledgement letter|segregat": (0.15, "client-assets"),
    r"market abuse|STOR\b|insider dealing|manipulat|spoofing|layering|surveillance": (0.15, "market-abuse"),
    r"transaction report|MiFIR|RTS 22|trade repositor|EMIR\b": (0.12, "reporting"),
    r"SMCR|senior manager|certification regime|conduct rules": (0.12, "smcr"),
    r"best execution|order handling|allocation": (0.10, "conduct"),
    r"operational resilience|important business service|impact tolerance|incident report": (0.12, "resilience"),
    r"outsourc|third.part|cloud|critical third": (0.10, "third-party"),
    r"margin|CCP\b|central counterpart|clearing|default fund|porting": (0.12, "clearing"),
    r"position limit|position accountability|commodity derivative": (0.10, "commodities"),
    r"structured product|target market|product governance|PROD\b|Consumer Duty|fair value": (0.12, "product"),
    r"AML|money launder|sanction|financial crime|KYC": (0.12, "fincrime"),
    r"ICARA|MIFIDPRU|capital requirement|wind.down|K-factor": (0.10, "prudential"),
    r"custody|safe custody|CSDR|settlement": (0.10, "custody-settlement"),
    r"benchmark|BMR\b|reference price|closing price": (0.08, "benchmark"),
    # US CFTC / NFA supervision
    r"CFTC|Commodity Exchange Act|CEA\b|Part 190|DCO\b|designated contract market|swap execution facility": (0.12, "cftc"),
    r"customer funds|futures customer|Part 1\.2[05]|Part 22|30\.7|LSOC|residual interest": (0.15, "us-customer-funds"),
    r"Part 40|rule certification|self-certif|rule submission|rule amendment|rule filing": (0.12, "rule-filing"),
    r"Part 166|diligent supervision|NFA Rule 2-9|NFA Compliance Rule|Notice to Members": (0.12, "us-supervision"),
    r"NFA\b|National Futures Association|FCM\b|introducing broker|CPO\b|CTA\b|swap dealer": (0.10, "nfa"),
    r"large trader|Form 102|Form 40|ownership and control|position report": (0.12, "large-trader"),
    # Exchange rulebooks and discipline
    r"disciplin|business conduct committee|summary fine|summary action|settlement of charges|notice of charges|trading ban": (0.15, "disciplinary"),
    r"EFRP|exchange for related position|block trade|wash trad|prearranged|pre-execution|Rule 526|Rule 538": (0.14, "exchange-trading-practices"),
    r"Rule 575|disruptive (trading|practice)|Rule 432|Rule 539": (0.14, "disruptive-trading"),
    r"LME\b|warehous|warrant|LMEsword|lending guidance|backwardation limit": (0.12, "lme"),
    r"CME\b|CBOT\b|NYMEX\b|COMEX\b|Globex|MRAN|special executive report|SER\b": (0.10, "cme"),
    r"ICE Futures|circular|daily price limit": (0.08, "ice"),
    r"rulebook|exchange rule|member notice|membership requirement": (0.08, "exchange-rules"),
}

TIER2_THRESHOLD = 0.45  # combined top score needed to auto-invoke the LLM


@lru_cache(maxsize=1)
def get_model():
    from model2vec import StaticModel

    return StaticModel.from_pretrained(MODEL_NAME)


def embed(texts: list[str]) -> list[list[float]]:
    embs = get_model().encode(texts, show_progress_bar=False)
    return [[float(v) for v in e] for e in embs]


def rule_tags(text: str) -> list[tuple[str, float]]:
    """Return [(tag, boost)] for every rule pattern found in the text."""
    found = []
    for pattern, (boost, tag) in RULE_TAGS.items():
        if re.search(pattern, text, flags=re.IGNORECASE):
            found.append((tag, boost))
    return found


def score_change(change_id: str, top_n: int = 8) -> dict:
    """Rank controls for a change: DuckDB cosine similarity + keyword boosts.

    Persists candidate rows into assessment_controls (status=suggested) under a
    tier1 assessment record, and returns the scoring summary.
    """
    change = db.q("SELECT * FROM changes WHERE id = ?", [change_id])[0]
    text = f"{change['title']}\n{change['summary'] or ''}\n{change['raw_text'] or ''}"

    if change["embedding"] is None:
        emb = embed([text])[0]
        db.x("UPDATE changes SET embedding = ? WHERE id = ?", [emb, change_id])

    tags = rule_tags(text)
    tag_names = {t for t, _ in tags}

    rows = db.q(
        f"""
        SELECT c.id, c.code, c.name, c.keywords, c.department_id,
               1 - array_cosine_distance(c.embedding, (SELECT embedding FROM changes WHERE id = ?)) AS sim
        FROM controls c
        ORDER BY array_cosine_distance(c.embedding, (SELECT embedding FROM changes WHERE id = ?)) ASC
        LIMIT {int(top_n)}
        """,
        [change_id, change_id],
    )

    # Boost controls whose keywords overlap with fired rule tags / change text.
    candidates = []
    for r in rows:
        boost = 0.0
        ctl_kw = r["keywords"].lower()
        for pattern, (b, tag) in RULE_TAGS.items():
            if tag in tag_names and re.search(pattern, ctl_kw, flags=re.IGNORECASE):
                boost += b
        boost = min(boost, 0.3)
        candidates.append({**r, "boost": boost, "combined": float(r["sim"]) + boost})

    candidates.sort(key=lambda c: c["combined"], reverse=True)
    top_score = candidates[0]["combined"] if candidates else 0.0

    severity = "low"
    if top_score >= 0.65 or len(tags) >= 3:
        severity = "high"
    elif top_score >= TIER2_THRESHOLD:
        severity = "medium"

    # Persist a tier1 assessment + suggested control links. Previous tier1
    # suggestions are replaced, but human-reviewed (confirmed/rejected) links
    # are preserved and re-attached to the new assessment.
    with db.tx():
        old = db.q("SELECT id FROM assessments WHERE change_id = ? AND tier = 'tier1'", [change_id])
        for o in old:
            db.x(
                "DELETE FROM assessment_controls WHERE assessment_id = ? AND status = 'suggested'",
                [o["id"]],
            )
            db.x("DELETE FROM assessments WHERE id = ?", [o["id"]])

        assessment_id = db.new_id()
        db.x(
            "INSERT INTO assessments VALUES (?, ?, ?, ?, 'tier1', ?, 0, 0, FALSE, ?)",
            [
                assessment_id,
                change_id,
                f"Tier 1 semantic match. Rule tags fired: {', '.join(sorted(tag_names)) or 'none'}.",
                severity,
                MODEL_NAME,
                db.now(),
            ],
        )
        # Re-home reviewed links whose assessment row was just deleted.
        db.x(
            """UPDATE assessment_controls SET assessment_id = ? WHERE change_id = ?
               AND assessment_id NOT IN (SELECT id FROM assessments WHERE change_id = ?)""",
            [assessment_id, change_id, change_id],
        )
        linked = {
            r["control_id"]
            for r in db.q(
                "SELECT control_id FROM assessment_controls WHERE change_id = ?", [change_id]
            )
        }
        for c in candidates:
            if c["id"] in linked:
                continue  # already linked (reviewed, or suggested by Tier 2)
            db.x(
                "INSERT INTO assessment_controls VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'suggested')",
                [
                    db.new_id(),
                    assessment_id,
                    change_id,
                    c["id"],
                    round(float(c["sim"]), 4),
                    round(c["boost"], 4),
                    round(c["combined"], 4),
                    f"Semantic similarity {c['sim']:.2f}"
                    + (f" + rule boost {c['boost']:.2f}" if c["boost"] else ""),
                ],
            )

        db.x("UPDATE changes SET priority = ? WHERE id = ?", [severity, change_id])
        db.audit(
            "tier1-matcher",
            "change",
            change_id,
            "tier1_scored",
            f"top score {top_score:.2f}, severity {severity}, tags: {', '.join(sorted(tag_names)) or 'none'}",
        )

    return {
        "assessment_id": assessment_id,
        "top_score": top_score,
        "severity": severity,
        "tags": sorted(tag_names),
        "candidates": candidates,
        "tier2_recommended": top_score >= TIER2_THRESHOLD,
    }
