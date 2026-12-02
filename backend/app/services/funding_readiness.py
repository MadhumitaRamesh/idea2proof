from typing import Any

from sqlalchemy.orm import Session

from app.db.models import (
    Document,
    FinancialPlan,
    FounderProfile,
    FraudFlag,
    FundCheck,
    Idea,
    ScoreSnapshot,
    User,
)
from app.services.settings_service import get_setting


def compute_funding_readiness(db: Session, idea: Idea) -> dict[str, Any]:
    cfg = get_setting(db, "funding_readiness") or {}
    weights = cfg.get(
        "weights",
        {
            "identity": 20,
            "idea_approved": 10,
            "demand": 30,
            "financial_plan": 20,
            "documents": 15,
            "no_fraud": 5,
        },
    )
    min_partner_score = int(cfg.get("min_partner_score", 75))

    founder = db.get(User, idea.founder_id)
    profile = db.query(FounderProfile).filter(FounderProfile.user_id == idea.founder_id).first()

    # 1. Identity verified (20)
    identity_ok = bool(
        founder
        and founder.email_verified
        and founder.phone_verified
        and profile
        and profile.verification_status == "approved"
    )
    pts_identity = int(weights["identity"]) if identity_ok else 0

    # 2. Idea approved (10)
    approved_states = {
        "live",
        "closed",
        "verdict_ready",
        "compliance",
        "documents_review",
        "funds_check",
        "funding",
        "launched",
    }
    idea_ok = idea.state in approved_states
    pts_idea = int(weights["idea_approved"]) if idea_ok else 0

    # 3. Demand (30: full marks only if score >= 70 with Medium or High confidence)
    snap = (
        db.query(ScoreSnapshot)
        .filter(ScoreSnapshot.idea_id == idea.id)
        .order_by(ScoreSnapshot.computed_at.desc(), ScoreSnapshot.id.desc())
        .first()
    )
    demand_ok = bool(
        snap and float(snap.demand_score) >= 70.0 and snap.confidence in ("Medium", "High")
    )
    if demand_ok:
        pts_demand = int(weights["demand"])
    elif snap:
        # Partial proportional credit capped at half when below Go/confidence gate
        pts_demand = min(
            int(weights["demand"]) // 2,
            int(round(float(snap.demand_score) / 100.0 * int(weights["demand"]) * 0.5)),
        )
    else:
        pts_demand = 0

    # 4. Financial plan complete (20)
    fin = db.query(FinancialPlan).filter(FinancialPlan.idea_id == idea.id).first()
    fin_ok = fin is not None
    pts_fin = int(weights["financial_plan"]) if fin_ok else 0

    # 5. Documents verified (15)
    docs = db.query(Document).filter(Document.idea_id == idea.id).all()
    approved_docs = [d for d in docs if d.status == "approved"]
    docs_ok = bool(docs) and len(approved_docs) == len(docs)
    if docs_ok:
        pts_docs = int(weights["documents"])
    elif approved_docs:
        pts_docs = int(round((len(approved_docs) / len(docs)) * int(weights["documents"])))
    else:
        pts_docs = 0

    # 6. No open fraud flags (5)
    open_flags = (
        db.query(FraudFlag)
        .filter(
            FraudFlag.status == "open",
            (FraudFlag.idea_id == idea.id) | (FraudFlag.user_id == idea.founder_id),
        )
        .count()
    )
    no_fraud_ok = open_flags == 0
    pts_fraud = int(weights["no_fraud"]) if no_fraud_ok else 0

    # Funds check gate
    funds_check = (
        db.query(FundCheck)
        .filter(FundCheck.idea_id == idea.id)
        .order_by(FundCheck.checked_at.desc())
        .first()
    )
    funds_ok = funds_check is not None

    total_score = pts_identity + pts_idea + pts_demand + pts_fin + pts_docs + pts_fraud
    all_gates_passed = bool(
        identity_ok and idea_ok and demand_ok and fin_ok and docs_ok and funds_ok and no_fraud_ok
    )
    partner_eligible = total_score >= min_partner_score and all_gates_passed

    return {
        "score": total_score,
        "min_partner_score": min_partner_score,
        "all_gates_passed": all_gates_passed,
        "partner_eligible": partner_eligible,
        "breakdown": {
            "identity": {
                "earned": pts_identity,
                "max": int(weights["identity"]),
                "passed": identity_ok,
            },
            "idea_approved": {
                "earned": pts_idea,
                "max": int(weights["idea_approved"]),
                "passed": idea_ok,
            },
            "demand": {"earned": pts_demand, "max": int(weights["demand"]), "passed": demand_ok},
            "financial_plan": {
                "earned": pts_fin,
                "max": int(weights["financial_plan"]),
                "passed": fin_ok,
            },
            "documents": {"earned": pts_docs, "max": int(weights["documents"]), "passed": docs_ok},
            "no_fraud": {
                "earned": pts_fraud,
                "max": int(weights["no_fraud"]),
                "passed": no_fraud_ok,
            },
        },
        "funds_checked": funds_ok,
    }
