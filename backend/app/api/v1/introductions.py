from typing import Literal

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_client_ip, require_founder, require_partner, require_verified_user
from app.core.errors import AppError
from app.db.models import Idea, Introduction, Partner, PitchPack, User
from app.db.session import get_db
from app.services.audit import record_audit
from app.services.funding_readiness import compute_funding_readiness
from app.services.notifications import send_notification

router = APIRouter(prefix="/introductions", tags=["introductions"])


class IntroCreateRequest(BaseModel):
    idea_id: int
    message: str = Field(min_length=10, max_length=500)


class IntroDecisionRequest(BaseModel):
    decision: Literal["accepted", "declined"]
    founder_reply: str | None = Field(default=None, max_length=500)


class IntroStatusUpdate(BaseModel):
    status: Literal["meeting", "closed"]


def _serialize_intro(db: Session, intro: Introduction, viewer_role: str) -> dict:
    partner = db.get(Partner, intro.partner_id)
    partner_user = db.get(User, partner.user_id) if partner else None
    founder = db.get(User, intro.founder_id)
    idea = db.get(Idea, intro.idea_id)
    pack = (
        db.query(PitchPack)
        .filter(PitchPack.idea_id == intro.idea_id)
        .order_by(PitchPack.version.desc())
        .first()
    )

    revealed = intro.status in ("accepted", "meeting", "closed")
    return {
        "id": intro.id,
        "idea_id": intro.idea_id,
        "teaser_code": f"DEAL-{intro.idea_id:04d}",
        "idea_title": idea.title if (idea and (revealed or viewer_role == "founder")) else None,
        "category_name": idea.category.name if (idea and idea.category) else None,
        "partner_org": partner.org_name if partner else "Partner",
        "partner_type": partner.partner_type if partner else "vc",
        "partner_website": partner.website if partner else None,
        "partner_contact": (
            {"name": partner_user.full_name, "email": partner_user.email}
            if (partner_user and (revealed or viewer_role == "founder"))
            else None
        ),
        "founder_contact": (
            {
                "name": founder.full_name,
                "email": founder.email,
                "phone": founder.phone,
                "city": founder.city,
            }
            if (founder and revealed)
            else None
        ),
        "pitch_pack_id": pack.id if (pack and revealed) else None,
        "message": intro.message,
        "founder_reply": intro.founder_reply,
        "status": intro.status,
        "created_at": intro.created_at.isoformat(),
        "updated_at": intro.updated_at.isoformat(),
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def request_introduction(
    payload: IntroCreateRequest,
    request: Request,
    user: User = Depends(require_partner),
    db: Session = Depends(get_db),
):
    partner = db.query(Partner).filter(Partner.user_id == user.id).first()
    if not partner or partner.approval_status != "approved":
        raise AppError(
            code="PARTNER_APPROVAL_REQUIRED",
            message="Only approved partners can request introductions.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    idea = db.get(Idea, payload.idea_id)
    if not idea:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )

    readiness = compute_funding_readiness(db, idea)
    if not readiness["partner_eligible"]:
        raise AppError(
            code="NOT_PARTNER_ELIGIBLE",
            message="This idea is not currently open for partner introductions.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    existing = (
        db.query(Introduction)
        .filter(Introduction.idea_id == idea.id, Introduction.partner_id == partner.id)
        .first()
    )
    if existing:
        raise AppError(
            code="INTRO_ALREADY_EXISTS",
            message="You have already requested an introduction for this idea.",
            status_code=status.HTTP_409_CONFLICT,
        )

    intro = Introduction(
        idea_id=idea.id,
        partner_id=partner.id,
        founder_id=idea.founder_id,
        message=payload.message.strip(),
        status="requested",
    )
    db.add(intro)
    db.flush()

    founder = db.get(User, idea.founder_id)
    if founder:
        send_notification(
            db,
            user=founder,
            event_type="intro_requested",
            title=f"Introduction request from {partner.org_name}",
            body=f"{partner.org_name} ({partner.partner_type.upper()}) wants to connect about '{idea.title}'. Accept to share contact details.",
            link_url=f"/founder/ideas/{idea.id}/intros",
        )

    record_audit(
        db,
        user.id,
        "intro_requested",
        "introductions",
        intro.id,
        {"idea_id": idea.id, "partner_id": partner.id},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(intro)
    return {"introduction": _serialize_intro(db, intro, viewer_role="partner")}


@router.get("/partner")
def list_partner_introductions(
    page: int = 1,
    page_size: int = 20,
    user: User = Depends(require_partner),
    db: Session = Depends(get_db),
):
    partner = db.query(Partner).filter(Partner.user_id == user.id).first()
    if not partner:
        return {"items": [], "total": 0, "page": page, "page_size": page_size}
    q = db.query(Introduction).filter(Introduction.partner_id == partner.id)
    total = q.count()
    items = (
        q.order_by(Introduction.updated_at.desc())
        .offset((max(1, page) - 1) * min(50, page_size))
        .limit(min(50, page_size))
        .all()
    )
    return {
        "items": [_serialize_intro(db, i, viewer_role="partner") for i in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/founder")
def list_founder_introductions(
    idea_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    q = db.query(Introduction).filter(Introduction.founder_id == user.id)
    if idea_id is not None:
        q = q.filter(Introduction.idea_id == idea_id)
    total = q.count()
    items = (
        q.order_by(Introduction.updated_at.desc())
        .offset((max(1, page) - 1) * min(50, page_size))
        .limit(min(50, page_size))
        .all()
    )
    return {
        "items": [_serialize_intro(db, i, viewer_role="founder") for i in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/{intro_id}/respond")
def respond_to_introduction(
    intro_id: int,
    payload: IntroDecisionRequest,
    request: Request,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    intro = db.get(Introduction, intro_id)
    if not intro or intro.founder_id != user.id:
        raise AppError(
            code="INTRO_NOT_FOUND",
            message="Introduction not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if intro.status != "requested":
        raise AppError(
            code="INTRO_ALREADY_DECIDED",
            message=f"Introduction is already in '{intro.status}' state.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    intro.status = payload.decision
    intro.founder_reply = payload.founder_reply.strip() if payload.founder_reply else None

    partner = db.get(Partner, intro.partner_id)
    partner_user = db.get(User, partner.user_id) if partner else None
    if partner_user:
        send_notification(
            db,
            user=partner_user,
            event_type=f"intro_{payload.decision}",
            title=f"Founder {payload.decision} your introduction (DEAL-{intro.idea_id:04d})",
            body=(
                "Founder contact details are now unlocked in your Partner Hub."
                if payload.decision == "accepted"
                else "The founder declined this introduction request."
            ),
            link_url="/partner",
        )

    record_audit(
        db,
        user.id,
        f"intro_{payload.decision}",
        "introductions",
        intro.id,
        {},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(intro)
    return {"introduction": _serialize_intro(db, intro, viewer_role="founder")}


@router.patch("/{intro_id}/status")
def update_intro_tracking_status(
    intro_id: int,
    payload: IntroStatusUpdate,
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
):
    intro = db.get(Introduction, intro_id)
    if not intro:
        raise AppError(
            code="INTRO_NOT_FOUND",
            message="Introduction not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    partner = db.get(Partner, intro.partner_id)
    is_founder = intro.founder_id == user.id
    is_partner = bool(partner and partner.user_id == user.id)
    if not (is_founder or is_partner):
        raise AppError(
            code="FORBIDDEN", message="Not allowed.", status_code=status.HTTP_403_FORBIDDEN
        )
    if intro.status not in ("accepted", "meeting"):
        raise AppError(
            code="INVALID_TRANSITION",
            message="Only accepted introductions can move to meeting or closed.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    intro.status = payload.status
    other_user = db.get(User, partner.user_id if is_founder else intro.founder_id)
    if other_user:
        send_notification(
            db,
            user=other_user,
            event_type=f"intro_{payload.status}",
            title=f"Introduction status updated to {payload.status}",
            body=f"DEAL-{intro.idea_id:04d} introduction is now marked '{payload.status}'.",
            link_url="/partner" if is_founder else f"/founder/ideas/{intro.idea_id}/intros",
        )
    db.commit()
    db.refresh(intro)
    return {
        "introduction": _serialize_intro(
            db, intro, viewer_role="founder" if is_founder else "partner"
        )
    }
