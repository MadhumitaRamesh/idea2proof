from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import require_verified_user
from app.core.errors import AppError
from app.db.models import CommentTheme, FinancialPlan, Idea, Pledge, Response, ScoreSnapshot, User
from app.db.session import get_db
from app.services.scoring import recompute_and_store_snapshot
from app.services.settings_service import get_setting
from app.services.simulator import run_risk_simulation

router = APIRouter(prefix="/results", tags=["results"])


class RiskSimRequest(BaseModel):
    first_batch_units: int = Field(ge=10, le=100000)
    selling_price_inr: float = Field(gt=0)
    variable_cost_inr: float = Field(ge=0)
    fixed_cost_inr: float = Field(ge=0)
    reach: int = Field(ge=50, le=5000000)
    loss_threshold_inr: float = Field(default=0.0, ge=0)
    tri_low: float = Field(default=0.20, gt=0, lt=1)
    tri_mode: float = Field(default=0.35, gt=0, lt=1)
    tri_high: float = Field(default=0.50, gt=0, lt=1)


def _check_idea_results_access(idea: Idea, user: User) -> None:
    if user.role in ("super_admin", "moderator", "verifier"):
        return
    if idea.founder_id != user.id:
        raise AppError(
            code="FORBIDDEN",
            message="Only the idea founder can view detailed validation results.",
            status_code=status.HTTP_403_FORBIDDEN,
        )


@router.get("/{idea_id}")
def get_idea_results(
    idea_id: int,
    recompute: bool = False,
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    _check_idea_results_access(idea, user)

    snap = (
        db.query(ScoreSnapshot)
        .filter(ScoreSnapshot.idea_id == idea_id)
        .order_by(ScoreSnapshot.computed_at.desc(), ScoreSnapshot.id.desc())
        .first()
    )
    if snap is None or recompute:
        snap = recompute_and_store_snapshot(db, idea_id)

    themes = (
        db.query(CommentTheme)
        .filter(CommentTheme.idea_id == idea_id)
        .order_by(CommentTheme.count.desc())
        .all()
    )
    fin = db.query(FinancialPlan).filter(FinancialPlan.idea_id == idea_id).first()

    return {
        "idea_id": idea.id,
        "idea_title": idea.title,
        "idea_state": idea.state,
        "listed_price_inr": idea.listed_price_inr,
        "snapshot": {
            "n_total": snap.n_total,
            "n_eff": float(snap.n_eff),
            "demand_score": float(snap.demand_score),
            "score_low": float(snap.score_low),
            "score_high": float(snap.score_high),
            "confidence": snap.confidence,
            "components": {
                "interest": float(snap.interest_score),
                "pledge": float(snap.pledge_score),
                "sentiment": float(snap.sentiment_score),
                "price_accept": float(snap.price_accept_score),
                "engagement": float(snap.engagement_score),
            },
            "sentiment_note": snap.sentiment_note,
            "verdict": snap.verdict,
            "reasons": snap.reasons_json,
            "suggestions": snap.suggestions_json,
            "variant_winner": snap.variant_winner_json,
            "price_lab": snap.price_lab_json,
            "computed_at": snap.computed_at.isoformat(),
        },
        "comment_themes": [
            {
                "bigram": t.bigram,
                "count": t.count,
                "avg_sentiment": float(t.avg_sentiment),
            }
            for t in themes
        ],
        "saved_risk_simulation": fin.risk_results_json if fin else None,
    }


@router.post("/{idea_id}/simulate")
def simulate_idea_risk(
    idea_id: int,
    payload: RiskSimRequest,
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    _check_idea_results_access(idea, user)
    if not (payload.tri_low <= payload.tri_mode <= payload.tri_high):
        raise AppError(
            code="INVALID_TRIANGULAR",
            message="Triangular parameters must satisfy low <= mode <= high.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    voters_n = (
        db.query(Response)
        .filter(Response.idea_id == idea_id, Response.is_flagged.is_(False))
        .count()
    )
    pledges_k = (
        db.query(Pledge)
        .filter(
            Pledge.idea_id == idea_id,
            Pledge.status.in_(("pledged", "charge_pending", "charged_test")),
        )
        .count()
    )

    sim_cfg = get_setting(db, "risk_simulator") or {}
    result = run_risk_simulation(
        first_batch_units=payload.first_batch_units,
        selling_price=payload.selling_price_inr,
        variable_cost=payload.variable_cost_inr,
        fixed_cost=payload.fixed_cost_inr,
        reach=payload.reach,
        pledges_k=pledges_k,
        voters_n=voters_n,
        loss_threshold=payload.loss_threshold_inr,
        tri_low=payload.tri_low,
        tri_mode=payload.tri_mode,
        tri_high=payload.tri_high,
        max_loss_prob=float(sim_cfg.get("safe_batch_max_loss_prob", 0.15)),
        runs=int(sim_cfg.get("runs", 5000)),
        seed=int(sim_cfg.get("seed", 42)),
    )

    fin = db.query(FinancialPlan).filter(FinancialPlan.idea_id == idea_id).first()
    if fin:
        fin.reach_estimate = payload.reach
        fin.risk_results_json = result
        db.commit()

    return {"simulation": result}
