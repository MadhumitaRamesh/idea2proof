import hashlib
import json
import re
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import Idea
from app.services.settings_service import get_setting

VAGUE_WORDS = {
    "amazing",
    "awesome",
    "revolutionary",
    "disruptive",
    "world-class",
    "best ever",
    "everyone",
    "magic",
    "guaranteed",
    "game-changing",
}


def compute_idea_proof_hash(idea: Idea) -> str:
    canonical = {
        "title": idea.title.strip(),
        "problem": idea.problem.strip(),
        "solution": idea.solution.strip(),
        "listed_price_inr": idea.listed_price_inr,
        "target_age_bands": sorted(idea.target_age_bands or []),
        "target_cities": sorted(idea.target_cities or []),
        "variants": [
            {"name": v.name.strip(), "description": v.description.strip(), "price_inr": v.price_inr}
            for v in (idea.variants or [])
        ],
    }
    raw = json.dumps(canonical, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def check_prohibited_words(db: Session, *texts: str) -> list[str]:
    prohibited = get_setting(db, "prohibited_words") or []
    combined = " ".join(t or "" for t in texts).lower()
    hits = []
    for word in prohibited:
        w = str(word).strip().lower()
        if w and re.search(rf"\b{re.escape(w)}\b", combined):
            hits.append(w)
    return hits


def find_similar_ideas(
    db: Session, *, title: str, problem: str, exclude_idea_id: int | None = None
) -> list[dict]:
    sql = text(
        """
        SELECT
            id,
            title,
            state,
            GREATEST(similarity(title, :title), similarity(problem, :problem)) AS sim_score
        FROM ideas
        WHERE (:exclude_id IS NULL OR id <> :exclude_id)
          AND (similarity(title, :title) >= 0.35 OR similarity(problem, :problem) >= 0.35)
        ORDER BY sim_score DESC
        LIMIT 5
        """
    )
    rows = db.execute(
        sql, {"title": title, "problem": problem, "exclude_id": exclude_idea_id}
    ).mappings()
    return [
        {
            "idea_id": r["id"],
            "title": r["title"],
            "state": r["state"],
            "similarity": round(float(r["sim_score"]), 3),
        }
        for r in rows
    ]


def evaluate_idea_quality(db: Session, idea: Idea) -> dict[str, Any]:
    hard_errors: list[dict[str, str]] = []
    soft_warnings: list[dict[str, str]] = []

    desc_len = len((idea.problem or "").strip()) + len((idea.solution or "").strip())
    if desc_len < 80:
        hard_errors.append(
            {
                "field": "problem",
                "message": f"Combined problem and solution description must be at least 80 characters (currently {desc_len}).",
            }
        )

    if not idea.listed_price_inr or idea.listed_price_inr <= 0:
        hard_errors.append(
            {"field": "listed_price_inr", "message": "A valid selling price in INR is required."}
        )

    if not idea.target_age_bands or not idea.target_cities:
        hard_errors.append(
            {
                "field": "target_audience",
                "message": "Select at least one target age band and one target city.",
            }
        )

    if not idea.variants or len(idea.variants) < 1:
        hard_errors.append({"field": "variants", "message": "Add at least 1 product variant."})

    prohibited_hits = check_prohibited_words(db, idea.title, idea.problem, idea.solution)
    if prohibited_hits:
        hard_errors.append(
            {
                "field": "content",
                "message": f"Contains prohibited terms: {', '.join(prohibited_hits)}.",
            }
        )

    # Soft warnings
    combined_lower = f"{idea.title} {idea.problem} {idea.solution}".lower()
    vague_found = [w for w in sorted(VAGUE_WORDS) if w in combined_lower]
    if vague_found:
        soft_warnings.append(
            {
                "field": "solution",
                "message": f"Avoid vague marketing claims ({', '.join(vague_found[:4])}); concrete product details score better.",
            }
        )

    if not idea.media:
        soft_warnings.append(
            {
                "field": "media",
                "message": "Adding at least 1 product photo improves voter engagement.",
            }
        )

    if not idea.video_url:
        soft_warnings.append(
            {
                "field": "video_url",
                "message": "Optional short demo video link can help voters understand your product.",
            }
        )

    similar = find_similar_ideas(
        db, title=idea.title, problem=idea.problem, exclude_idea_id=idea.id
    )
    if similar:
        soft_warnings.append(
            {
                "field": "title",
                "message": f"Similar idea(s) detected on the platform (top match: '{similar[0]['title']}').",
            }
        )

    return {
        "can_submit": len(hard_errors) == 0,
        "hard_errors": hard_errors,
        "soft_warnings": soft_warnings,
        "similar_ideas": similar,
    }
