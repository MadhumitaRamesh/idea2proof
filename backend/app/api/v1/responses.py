from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import get_client_ip, require_voter_or_founder
from app.core.errors import AppError
from app.core.rate_limit import limiter
from app.core.security import sha256_hex
from app.db.models import (
    FraudFlag,
    Idea,
    IdeaVariant,
    Pledge,
    PriceAnswer,
    Referral,
    Response,
    User,
)
from app.db.session import get_db
from app.services.fraud import (
    compute_voter_trust_weight,
    evaluate_response_fraud,
    is_spam_comment,
)
from app.services.notifications import send_notification
from app.services.rewards import award_points, check_and_award_badges
from app.services.settings_service import get_setting

router = APIRouter(prefix="/responses", tags=["responses"])


class PriceAnswersInput(BaseModel):
    too_cheap: int = Field(ge=0)
    bargain: int = Field(ge=0)
    getting_expensive: int = Field(ge=0)
    too_expensive: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_monotonic(self):
        if not (self.too_cheap <= self.bargain <= self.getting_expensive <= self.too_expensive):
            raise ValueError(
                "Prices must be in order: too_cheap <= bargain <= getting_expensive <= too_expensive"
            )
        return self


class ResponseSubmitRequest(BaseModel):
    idea_id: int
    variant_id: int | None = None
    buy_intent: Literal["yes", "maybe", "no"]
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=500)
    price_answers: PriceAnswersInput
    pledge_quantity: int | None = Field(default=None, ge=1, le=5)
    referral_code: str | None = Field(default=None, max_length=40)


def _trigger_score_recompute_if_available(db: Session, idea_id: int) -> None:
    try:
        from app.services.scoring import recompute_and_store_snapshot

        recompute_and_store_snapshot(db, idea_id)
    except ImportError:
        pass


@router.post("", status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
def submit_or_update_response(
    payload: ResponseSubmitRequest,
    request: Request,
    user: User = Depends(require_voter_or_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, payload.idea_id)
    if not idea:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    if idea.founder_id == user.id:
        raise AppError(
            code="OWN_IDEA_FORBIDDEN",
            message="You cannot respond to or pledge on your own idea.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if idea.state != "live":
        raise AppError(
            code="IDEA_NOT_LIVE",
            message="Responses are only accepted while an idea is live.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if payload.variant_id is not None:
        v = (
            db.query(IdeaVariant)
            .filter(IdeaVariant.id == payload.variant_id, IdeaVariant.idea_id == idea.id)
            .first()
        )
        if not v:
            raise AppError(
                code="INVALID_VARIANT",
                message="Selected variant does not belong to this idea.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    now = datetime.now(UTC)
    existing = (
        db.query(Response).filter(Response.idea_id == idea.id, Response.user_id == user.id).first()
    )

    comment_text = payload.comment.strip() if payload.comment else None
    spam = is_spam_comment(comment_text)

    if existing:
        editable_until = (
            existing.editable_until
            if existing.editable_until.tzinfo
            else existing.editable_until.replace(tzinfo=UTC)
        )
        if now > editable_until:
            raise AppError(
                code="EDIT_WINDOW_EXPIRED",
                message="Responses can only be edited within 24 hours of submission.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        existing.variant_id = payload.variant_id
        existing.buy_intent = payload.buy_intent
        existing.rating = payload.rating
        existing.comment = comment_text
        existing.is_spam = spam
        if existing.price_answer:
            existing.price_answer.too_cheap = payload.price_answers.too_cheap
            existing.price_answer.bargain = payload.price_answers.bargain
            existing.price_answer.getting_expensive = payload.price_answers.getting_expensive
            existing.price_answer.too_expensive = payload.price_answers.too_expensive
        else:
            db.add(
                PriceAnswer(
                    response_id=existing.id,
                    idea_id=idea.id,
                    **payload.price_answers.model_dump(),
                )
            )
        db.commit()
        _trigger_score_recompute_if_available(db, idea.id)
        return {
            "response_id": existing.id,
            "updated": True,
            "is_flagged": existing.is_flagged,
            "points_awarded": 0,
        }

    # Daily cap of 30 responses per voter
    rules = get_setting(db, "reward_rules") or {}
    daily_resp_cap = int(rules.get("daily_responses_cap", 30))
    since_24h = now - timedelta(hours=24)
    today_count = (
        db.query(func.count(Response.id))
        .filter(Response.user_id == user.id, Response.created_at >= since_24h)
        .scalar()
        or 0
    )
    if today_count >= daily_resp_cap:
        raise AppError(
            code="DAILY_RESPONSE_CAP",
            message=f"You have reached the daily cap of {daily_resp_cap} responses.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    device_id = request.headers.get("x-device-id")
    ip_hash = sha256_hex(get_client_ip(request))
    is_flagged, fraud_reasons = evaluate_response_fraud(
        db, user=user, idea_id=idea.id, device_id=device_id, ip_hash=ip_hash
    )
    trust_weight = compute_voter_trust_weight(db, user, is_flagged=is_flagged)

    ref_row = None
    if payload.referral_code:
        ref_row = (
            db.query(Referral)
            .filter(
                Referral.code == payload.referral_code.strip(),
                Referral.idea_id == idea.id,
                Referral.referrer_id != user.id,
            )
            .first()
        )

    resp = Response(
        idea_id=idea.id,
        user_id=user.id,
        variant_id=payload.variant_id,
        buy_intent=payload.buy_intent,
        rating=payload.rating,
        comment=comment_text,
        is_spam=spam,
        is_flagged=is_flagged,
        trust_weight=trust_weight,
        device_id=device_id,
        ip_hash=ip_hash,
        referral_id=ref_row.id if ref_row else None,
        editable_until=now + timedelta(hours=24),
    )
    db.add(resp)
    db.flush()

    db.add(
        PriceAnswer(
            response_id=resp.id,
            idea_id=idea.id,
            **payload.price_answers.model_dump(),
        )
    )

    for code, detail in fraud_reasons:
        db.add(
            FraudFlag(
                user_id=user.id,
                idea_id=idea.id,
                response_id=resp.id,
                device_fingerprint=device_id,
                reason_code=code,
                details=detail,
                status="open",
            )
        )

    points_awarded = 0
    if not is_flagged:
        if not spam:
            word_count = len((comment_text or "").split())
            min_words = int(rules.get("min_comment_words", 15))
            pts = (
                int(rules.get("response_with_comment_points", 10))
                if word_count >= min_words
                else int(rules.get("response_basic_points", 5))
            )
            points_awarded += award_points(
                db,
                user_id=user.id,
                event_type="response_quality" if word_count >= min_words else "response_basic",
                points=pts,
                reference_type="response",
                reference_id=resp.id,
                note=f"Responded to '{idea.title}'",
            )

        if ref_row:
            ref_row.verified_responses += 1
            ref_pts = int(rules.get("referral_verified_points", 5))
            award_points(
                db,
                user_id=ref_row.referrer_id,
                event_type="referral_verified",
                points=ref_pts,
                reference_type="referral",
                reference_id=ref_row.id,
                note=f"Referral produced a verified response on '{idea.title}'",
            )

    pledge_id = None
    if payload.pledge_quantity:
        # Row-lock idea while inserting pledge
        db.execute(select(Idea).where(Idea.id == idea.id).with_for_update()).scalar_one()
        unit_price = idea.listed_price_inr
        if payload.variant_id:
            v = db.get(IdeaVariant, payload.variant_id)
            if v and v.price_inr:
                unit_price = v.price_inr
        pledge = Pledge(
            idea_id=idea.id,
            user_id=user.id,
            response_id=resp.id,
            quantity=payload.pledge_quantity,
            unit_price_inr=unit_price,
            total_inr=unit_price * payload.pledge_quantity,
            status="pledged",
        )
        db.add(pledge)
        db.flush()
        pledge_id = pledge.id
        if not is_flagged:
            pledge_pts = int(rules.get("pledge_points", 20))
            points_awarded += award_points(
                db,
                user_id=user.id,
                event_type="pledge",
                points=pledge_pts,
                reference_type="pledge",
                reference_id=pledge.id,
                note=f"Promised to buy {payload.pledge_quantity} unit(s) of '{idea.title}'",
            )

    new_badges = check_and_award_badges(db, user.id)

    # Notify founder on milestone counts (10, 30, 50, 100)
    total_resp = (
        db.query(func.count(Response.id))
        .filter(Response.idea_id == idea.id, Response.is_flagged.is_(False))
        .scalar()
        or 0
    )
    if total_resp in (10, 30, 50, 100):
        founder = db.get(User, idea.founder_id)
        if founder:
            send_notification(
                db,
                user=founder,
                event_type="response_milestone",
                title=f"'{idea.title}' reached {total_resp} verified responses!",
                body="Open your Results & Price Lab to review updated Demand Score and pricing curves.",
                link_url=f"/founder/ideas/{idea.id}/results",
            )

    db.commit()
    _trigger_score_recompute_if_available(db, idea.id)

    return {
        "response_id": resp.id,
        "pledge_id": pledge_id,
        "updated": False,
        "is_flagged": is_flagged,
        "is_spam": spam,
        "trust_weight": float(trust_weight),
        "points_awarded": points_awarded,
        "new_badges": new_badges,
        "pledge_notice": "You are promising to buy. You are not paying now." if pledge_id else None,
    }


@router.get("/mine")
def list_my_responses(
    page: int = 1,
    page_size: int = 20,
    user: User = Depends(require_voter_or_founder),
    db: Session = Depends(get_db),
):
    q = db.query(Response).filter(Response.user_id == user.id)
    total = q.count()
    rows = (
        q.order_by(Response.created_at.desc())
        .offset((max(1, page) - 1) * min(50, page_size))
        .limit(min(50, page_size))
        .all()
    )
    idea_map = {
        i.id: i.title for i in db.query(Idea).filter(Idea.id.in_([r.idea_id for r in rows])).all()
    }
    return {
        "items": [
            {
                "id": r.id,
                "idea_id": r.idea_id,
                "idea_title": idea_map.get(r.idea_id, f"Idea #{r.idea_id}"),
                "buy_intent": r.buy_intent,
                "rating": r.rating,
                "comment": r.comment,
                "is_flagged": r.is_flagged,
                "editable_until": r.editable_until.isoformat(),
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }
