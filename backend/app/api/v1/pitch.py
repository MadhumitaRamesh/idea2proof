from fastapi import APIRouter, Depends, status
from fastapi.responses import FileResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import require_founder, require_verified_user
from app.core.errors import AppError
from app.db.models import (
    Document,
    FinancialPlan,
    FounderProfile,
    FundCheck,
    Idea,
    PitchPack,
    ScoreSnapshot,
    User,
)
from app.db.session import get_db
from app.services.file_storage import resolve_stored_file
from app.services.funding_readiness import compute_funding_readiness
from app.services.pdf import generate_pitch_pack_pdf
from app.services.scoring import recompute_and_store_snapshot

router = APIRouter(prefix="/pitch", tags=["pitch"])


@router.get("/ideas/{idea_id}/readiness")
def get_funding_readiness(
    idea_id: int,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    readiness = compute_funding_readiness(db, idea)
    latest_pack = (
        db.query(PitchPack)
        .filter(PitchPack.idea_id == idea.id)
        .order_by(PitchPack.version.desc())
        .first()
    )
    return {
        "idea_id": idea.id,
        "readiness": readiness,
        "latest_pitch_pack": (
            {
                "id": latest_pack.id,
                "version": latest_pack.version,
                "funding_readiness_score": latest_pack.funding_readiness_score,
                "generated_at": latest_pack.generated_at.isoformat(),
            }
            if latest_pack
            else None
        ),
    }


@router.post("/ideas/{idea_id}/generate", status_code=status.HTTP_201_CREATED)
def generate_idea_pitch_pack(
    idea_id: int,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )

    snap = (
        db.query(ScoreSnapshot)
        .filter(ScoreSnapshot.idea_id == idea.id)
        .order_by(ScoreSnapshot.computed_at.desc(), ScoreSnapshot.id.desc())
        .first()
    )
    if not snap:
        snap = recompute_and_store_snapshot(db, idea.id)

    fin = db.query(FinancialPlan).filter(FinancialPlan.idea_id == idea.id).first()
    fc = (
        db.query(FundCheck)
        .filter(FundCheck.idea_id == idea.id)
        .order_by(FundCheck.checked_at.desc())
        .first()
    )
    profile = db.query(FounderProfile).filter(FounderProfile.user_id == user.id).first()
    docs = db.query(Document).filter(Document.idea_id == idea.id).all()
    docs_approved = sum(1 for d in docs if d.status == "approved")

    readiness = compute_funding_readiness(db, idea)
    next_version = (
        int(
            db.query(func.coalesce(func.max(PitchPack.version), 0))
            .filter(PitchPack.idea_id == idea.id)
            .scalar()
            or 0
        )
        + 1
    )

    pdf_data = {
        "title": idea.title,
        "category": idea.category.name if idea.category else "Consumer Product",
        "listed_price_inr": idea.listed_price_inr,
        "target_audience": f"Ages {', '.join(idea.target_age_bands or [])} in {', '.join(idea.target_cities or [])}",
        "problem": idea.problem,
        "solution": idea.solution,
        "score": {
            "demand_score": float(snap.demand_score),
            "score_low": float(snap.score_low),
            "score_high": float(snap.score_high),
            "confidence": snap.confidence,
            "n_eff": float(snap.n_eff),
            "n_total": snap.n_total,
            "verdict": snap.verdict,
            "interest_score": float(snap.interest_score),
            "pledge_score": float(snap.pledge_score),
            "sentiment_score": float(snap.sentiment_score),
            "price_accept_score": float(snap.price_accept_score),
            "engagement_score": float(snap.engagement_score),
        },
        "price_lab": snap.price_lab_json or {},
        "risk": (fin.risk_results_json or {}) if fin else {},
        "financials": (
            {
                "unit_cost_inr": float(fin.unit_cost_inr),
                "selling_price_inr": float(fin.selling_price_inr),
                "unit_margin_inr": float(fin.unit_margin_inr),
                "break_even_units": fin.break_even_units,
                "first_batch_cost_inr": float(fin.first_batch_cost_inr),
                "total_needed_inr": float(fin.total_needed_inr),
                "payback_months": float(fin.payback_months) if fin.payback_months else None,
            }
            if fin
            else {}
        ),
        "available_funds_inr": int(fc.available_amount_inr) if fc else 0,
        "funds_label": fc.label if fc else "Not checked",
        "funding_gap_inr": int(fc.funding_gap_inr)
        if fc
        else int(fin.total_needed_inr if fin else 0),
        "identity_status": profile.verification_status if profile else "unsubmitted",
        "docs_approved": docs_approved,
        "docs_total": len(docs),
        "funding_readiness_score": readiness["score"],
    }

    rel_path = generate_pitch_pack_pdf(idea_id=idea.id, version=next_version, data=pdf_data)
    pack = PitchPack(
        idea_id=idea.id,
        founder_id=user.id,
        version=next_version,
        file_path=rel_path,
        funding_readiness_score=readiness["score"],
        readiness_breakdown_json=readiness["breakdown"],
    )
    db.add(pack)

    # If partner eligible and idea is in earlier post-verdict states, enable partner funding state
    if readiness["partner_eligible"] and idea.state in (
        "verdict_ready",
        "compliance",
        "documents_review",
        "funds_check",
    ):
        idea.state = "funding"

    db.commit()
    db.refresh(pack)
    return {
        "pitch_pack": {
            "id": pack.id,
            "version": pack.version,
            "funding_readiness_score": pack.funding_readiness_score,
            "partner_eligible": readiness["partner_eligible"],
            "generated_at": pack.generated_at.isoformat(),
        },
        "readiness": readiness,
    }


@router.get("/{pitch_id}/pdf")
def download_pitch_pack_pdf(
    pitch_id: int,
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
):
    pack = db.get(PitchPack, pitch_id)
    if not pack:
        raise AppError(
            code="PITCH_NOT_FOUND",
            message="Pitch pack not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if pack.founder_id != user.id and user.role not in ("super_admin", "verifier"):
        raise AppError(
            code="FORBIDDEN",
            message="Not allowed to download this pitch pack.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    path = resolve_stored_file(pack.file_path)
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=f"idea2proof_pitch_{pack.idea_id}_v{pack.version}.pdf",
    )
