from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import require_partner
from app.core.errors import AppError
from app.db.models import (
    Category,
    FinancialPlan,
    FounderProfile,
    FundCheck,
    Idea,
    Introduction,
    Partner,
    PitchPack,
    ScoreSnapshot,
    User,
)
from app.db.session import get_db
from app.services.funding_readiness import compute_funding_readiness

router = APIRouter(prefix="/partners", tags=["partners"])


class PartnerProfileUpdate(BaseModel):
    org_name: str | None = Field(default=None, min_length=2, max_length=200)
    website: str | None = Field(default=None, max_length=255)
    thesis: str | None = Field(default=None, max_length=1000)
    min_ticket_inr: int | None = Field(default=None, ge=0)
    max_ticket_inr: int | None = Field(default=None, ge=0)
    focus_categories: list[str] | None = None
    focus_cities: list[str] | None = None


def _get_partner(db: Session, user: User) -> Partner:
    p = db.query(Partner).filter(Partner.user_id == user.id).first()
    if not p:
        raise AppError(
            code="PARTNER_PROFILE_MISSING",
            message="Partner profile not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return p


@router.get("/profile")
def get_partner_profile(
    user: User = Depends(require_partner),
    db: Session = Depends(get_db),
):
    p = _get_partner(db, user)
    return {
        "partner": {
            "id": p.id,
            "org_name": p.org_name,
            "partner_type": p.partner_type,
            "website": p.website,
            "thesis": p.thesis,
            "min_ticket_inr": p.min_ticket_inr,
            "max_ticket_inr": p.max_ticket_inr,
            "focus_categories": p.focus_categories or [],
            "focus_cities": p.focus_cities or [],
            "approval_status": p.approval_status,
            "rejection_reason": p.rejection_reason,
        }
    }


@router.patch("/profile")
def update_partner_profile(
    payload: PartnerProfileUpdate,
    user: User = Depends(require_partner),
    db: Session = Depends(get_db),
):
    p = _get_partner(db, user)
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(p, k, v)
    db.commit()
    db.refresh(p)
    return {"updated": True, "org_name": p.org_name}


@router.get("/teasers")
def list_anonymous_teasers(
    category: str | None = None,
    min_score: float | None = None,
    min_ticket: int | None = None,
    max_ticket: int | None = None,
    city: str | None = None,
    page: int = 1,
    page_size: int = 20,
    user: User = Depends(require_partner),
    db: Session = Depends(get_db),
):
    partner = _get_partner(db, user)
    if partner.approval_status != "approved":
        raise AppError(
            code="PARTNER_APPROVAL_REQUIRED",
            message="Your partner account is pending administrator approval before viewing deal flow.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    existing_intros = {
        intro.idea_id: intro.status
        for intro in db.query(Introduction).filter(Introduction.partner_id == partner.id).all()
    }

    candidates = (
        db.query(Idea)
        .join(Category, Category.id == Idea.category_id)
        .filter(Idea.state.in_(("funding", "launched", "funds_check", "verdict_ready")))
        .all()
    )

    teasers = []
    for idea in candidates:
        readiness = compute_funding_readiness(db, idea)
        if not readiness["partner_eligible"]:
            continue

        snap = (
            db.query(ScoreSnapshot)
            .filter(ScoreSnapshot.idea_id == idea.id)
            .order_by(ScoreSnapshot.computed_at.desc(), ScoreSnapshot.id.desc())
            .first()
        )
        if not snap:
            continue

        fp = db.query(FounderProfile).filter(FounderProfile.user_id == idea.founder_id).first()
        founder_user = db.get(User, idea.founder_id)
        idea_city = (
            (fp.city if fp and fp.city else None)
            or (founder_user.city if founder_user and founder_user.city else None)
            or ((idea.target_cities or ["India"])[0])
        )

        fin = db.query(FinancialPlan).filter(FinancialPlan.idea_id == idea.id).first()
        fc = (
            db.query(FundCheck)
            .filter(FundCheck.idea_id == idea.id)
            .order_by(FundCheck.checked_at.desc())
            .first()
        )
        funding_need = int(fc.funding_gap_inr if fc else (fin.total_needed_inr if fin else 0))

        # Apply filters
        if category and idea.category.slug != category:
            continue
        if min_score is not None and float(snap.demand_score) < min_score:
            continue
        if min_ticket is not None and funding_need < min_ticket:
            continue
        if max_ticket is not None and funding_need > max_ticket:
            continue
        if city and city.strip().lower() not in idea_city.lower():
            continue

        pack = (
            db.query(PitchPack)
            .filter(PitchPack.idea_id == idea.id)
            .order_by(PitchPack.version.desc())
            .first()
        )

        # Strictly ANONYMOUS teaser: no founder PII, no brand title until intro accepted!
        teasers.append(
            {
                "idea_id": idea.id,
                "teaser_code": f"DEAL-{idea.id:04d}",
                "category_slug": idea.category.slug,
                "category_name": idea.category.name,
                "city": idea_city,
                "demand_score": float(snap.demand_score),
                "score_low": float(snap.score_low),
                "score_high": float(snap.score_high),
                "confidence": snap.confidence,
                "verdict": snap.verdict,
                "n_eff": float(snap.n_eff),
                "funding_need_inr": funding_need,
                "funding_readiness_score": readiness["score"],
                "has_pitch_pack": pack is not None,
                "is_demo": idea.is_demo,
                "intro_status": existing_intros.get(idea.id),
            }
        )

    teasers.sort(key=lambda t: t["demand_score"], reverse=True)
    total = len(teasers)
    p_size = min(50, max(1, page_size))
    offset = (max(1, page) - 1) * p_size
    return {
        "notice": "Idea2Proof facilitates introductions only — it never holds investor money or sells equity. Founder identity is revealed only after acceptance.",
        "items": teasers[offset : offset + p_size],
        "total": total,
        "page": page,
        "page_size": p_size,
    }
