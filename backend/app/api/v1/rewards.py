import secrets

from fastapi import APIRouter, Depends, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_voter_or_founder
from app.core.errors import AppError
from app.db.models import (
    Badge,
    FounderOfferCode,
    Perk,
    PerkClaim,
    RewardLedger,
    User,
    UserBadge,
)
from app.db.session import get_db
from app.services.file_storage import resolve_stored_file
from app.services.pdf import generate_certificate_pdf
from app.services.rewards import (
    count_quality_responses,
    ensure_default_badges_and_perks,
    get_level_info,
    get_user_lifetime_points,
    get_user_points_balance,
    get_user_profile_summary,
)

router = APIRouter(prefix="/rewards", tags=["rewards"])


@router.get("/dashboard")
def rewards_dashboard(
    user: User = Depends(require_voter_or_founder),
    db: Session = Depends(get_db),
):
    ensure_default_badges_and_perks(db)
    summary = get_user_profile_summary(db, user)

    badge_rows = (
        db.query(Badge, UserBadge.awarded_at)
        .join(UserBadge, UserBadge.badge_id == Badge.id)
        .filter(UserBadge.user_id == user.id)
        .all()
    )
    ledger = (
        db.query(RewardLedger)
        .filter(RewardLedger.user_id == user.id)
        .order_by(RewardLedger.created_at.desc())
        .limit(30)
        .all()
    )
    offers = (
        db.query(FounderOfferCode)
        .filter(FounderOfferCode.user_id == user.id)
        .order_by(FounderOfferCode.issued_at.desc())
        .all()
    )
    perks = db.query(Perk).filter(Perk.is_active.is_(True)).order_by(Perk.points_cost.asc()).all()
    claims = (
        db.query(PerkClaim, Perk.title)
        .join(Perk, Perk.id == PerkClaim.perk_id)
        .filter(PerkClaim.user_id == user.id)
        .order_by(PerkClaim.created_at.desc())
        .all()
    )

    return {
        "summary": summary,
        "notice": "Points can only be redeemed for community perks. Idea2Proof has no cash wallet and does not ship physical items.",
        "badges": [
            {
                "code": b.code,
                "name": b.name,
                "description": b.description,
                "icon": b.icon,
                "awarded_at": awarded_at.isoformat(),
            }
            for b, awarded_at in badge_rows
        ],
        "ledger": [
            {
                "id": entry.id,
                "event_type": entry.event_type,
                "points": entry.points,
                "note": entry.note,
                "created_at": entry.created_at.isoformat(),
            }
            for entry in ledger
        ],
        "founder_offers": [
            {
                "id": o.id,
                "idea_id": o.idea_id,
                "rank_position": o.rank_position,
                "code": o.code,
                "offer_title": o.offer_title,
                "issued_at": o.issued_at.isoformat(),
            }
            for o in offers
        ],
        "perks": [
            {
                "id": p.id,
                "title": p.title,
                "description": p.description,
                "points_cost": p.points_cost,
                "stock": p.stock,
            }
            for p in perks
        ],
        "claimed_perks": [
            {
                "id": c.id,
                "perk_title": title,
                "points_spent": c.points_spent,
                "claim_code": c.claim_code,
                "status": c.status,
                "created_at": c.created_at.isoformat(),
            }
            for c, title in claims
        ],
    }


@router.post("/perks/{perk_id}/redeem")
def redeem_perk(
    perk_id: int,
    user: User = Depends(require_voter_or_founder),
    db: Session = Depends(get_db),
):
    perk = db.execute(select(Perk).where(Perk.id == perk_id).with_for_update()).scalar_one_or_none()
    if not perk or not perk.is_active or perk.stock <= 0:
        raise AppError(
            code="PERK_UNAVAILABLE",
            message="This perk is currently unavailable or out of stock.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    balance = get_user_points_balance(db, user.id)
    if balance < perk.points_cost:
        raise AppError(
            code="INSUFFICIENT_POINTS",
            message=f"You need {perk.points_cost} points (current balance: {balance}).",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    perk.stock -= 1
    claim_code = f"PERK-{secrets.token_hex(4).upper()}"
    claim = PerkClaim(
        perk_id=perk.id,
        user_id=user.id,
        points_spent=perk.points_cost,
        claim_code=claim_code,
        status="issued",
    )
    db.add(claim)
    db.add(
        RewardLedger(
            user_id=user.id,
            event_type="perk_redeemed",
            points=-perk.points_cost,
            reference_type="perk",
            reference_id=perk.id,
            note=f"Redeemed '{perk.title}' ({claim_code})",
        )
    )
    db.commit()
    return {
        "claim_code": claim_code,
        "points_spent": perk.points_cost,
        "remaining_points": balance - perk.points_cost,
    }


@router.get("/certificate/pdf")
def download_contribution_certificate(
    user: User = Depends(require_voter_or_founder),
    db: Session = Depends(get_db),
):
    quality = count_quality_responses(db, user.id)
    if quality < 25:
        raise AppError(
            code="CERTIFICATE_LOCKED",
            message=f"Complete at least 25 quality responses (15+ words) to unlock your PDF certificate (currently {quality}/25).",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    lifetime = get_user_lifetime_points(db, user.id)
    level = get_level_info(db, lifetime)["name"]
    rel_path = generate_certificate_pdf(
        user_id=user.id,
        user_name=user.full_name,
        quality_responses=quality,
        total_points=lifetime,
        level_name=level,
    )
    path = resolve_stored_file(rel_path)
    return FileResponse(
        path, media_type="application/pdf", filename=f"idea2proof_certificate_{user.id}.pdf"
    )
