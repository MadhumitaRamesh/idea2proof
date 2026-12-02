import secrets

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.v1.ideas import serialize_idea
from app.core.deps import get_optional_user, require_verified_user
from app.core.errors import AppError
from app.db.models import Category, Idea, IdeaEvent, Referral, Response, User
from app.db.session import get_db
from app.services.idea_lifecycle import ensure_default_categories

router = APIRouter(prefix="/explore", tags=["explore"])


@router.get("")
def explore_ideas(
    category: str | None = None,
    city: str | None = None,
    min_price: int | None = None,
    max_price: int | None = None,
    q: str | None = None,
    sort: str = "trending",
    state: str = "live",
    page: int = 1,
    page_size: int = 12,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    ensure_default_categories(db)
    query = db.query(Idea).join(Category, Category.id == Idea.category_id)
    if state == "all_public":
        query = query.filter(
            Idea.state.in_(
                (
                    "live",
                    "closed",
                    "verdict_ready",
                    "compliance",
                    "documents_review",
                    "funds_check",
                    "funding",
                    "launched",
                )
            )
        )
    else:
        query = query.filter(Idea.state == "live")

    if category:
        query = query.filter(Category.slug == category)
    if min_price is not None:
        query = query.filter(Idea.listed_price_inr >= min_price)
    if max_price is not None:
        query = query.filter(Idea.listed_price_inr <= max_price)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Idea.title.ilike(term),
                Idea.problem.ilike(term),
                Idea.solution.ilike(term),
            )
        )

    all_matches = query.all()
    if city and city.strip():
        c_low = city.strip().lower()
        all_matches = [
            i
            for i in all_matches
            if any(c_low in str(tc).lower() for tc in (i.target_cities or []))
        ]

    # Sort
    if sort == "price_asc":
        all_matches.sort(key=lambda i: i.listed_price_inr)
    elif sort == "price_desc":
        all_matches.sort(key=lambda i: -i.listed_price_inr)
    elif sort == "newest":
        all_matches.sort(key=lambda i: i.created_at, reverse=True)
    else:
        # Trending: response count desc, then newest
        counts = dict(
            db.query(Response.idea_id, func.count(Response.id))
            .filter(Response.is_flagged.is_(False))
            .group_by(Response.idea_id)
            .all()
        )
        all_matches.sort(
            key=lambda i: (counts.get(i.id, 0), i.created_at.timestamp()), reverse=True
        )

    total = len(all_matches)
    p_size = min(50, max(1, page_size))
    offset = (max(1, page) - 1) * p_size
    page_items = all_matches[offset : offset + p_size]

    saved_ids: set[int] = set()
    responded_ids: set[int] = set()
    if user:
        saved_ids = {
            e.idea_id
            for e in db.query(IdeaEvent)
            .filter(IdeaEvent.user_id == user.id, IdeaEvent.event_type == "save")
            .all()
        }
        responded_ids = {
            r.idea_id for r in db.query(Response).filter(Response.user_id == user.id).all()
        }

    serialized = []
    for idea in page_items:
        item = serialize_idea(db, idea, include_private=False)
        item["is_saved"] = idea.id in saved_ids
        item["has_responded"] = idea.id in responded_ids
        serialized.append(item)

    return {
        "items": serialized,
        "total": total,
        "page": page,
        "page_size": p_size,
    }


@router.post("/{idea_id}/view")
def record_idea_view(
    idea_id: int,
    request: Request,
    ref: str | None = None,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    if ref:
        r = db.query(Referral).filter(Referral.code == ref, Referral.idea_id == idea_id).first()
        if r:
            r.clicks += 1
    db.add(
        IdeaEvent(
            idea_id=idea_id,
            user_id=user.id if user else None,
            device_id=request.headers.get("x-device-id"),
            event_type="view",
            referral_code=ref,
        )
    )
    db.commit()
    return {"recorded": True}


@router.post("/{idea_id}/save")
def toggle_save_idea(
    idea_id: int,
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    existing = (
        db.query(IdeaEvent)
        .filter(
            IdeaEvent.idea_id == idea_id,
            IdeaEvent.user_id == user.id,
            IdeaEvent.event_type == "save",
        )
        .first()
    )
    if existing:
        db.delete(existing)
        db.commit()
        return {"saved": False}
    db.add(IdeaEvent(idea_id=idea_id, user_id=user.id, event_type="save"))
    db.commit()
    return {"saved": True}


@router.post("/{idea_id}/share")
def create_share_link(
    idea_id: int,
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    ref = (
        db.query(Referral)
        .filter(Referral.idea_id == idea_id, Referral.referrer_id == user.id)
        .first()
    )
    if not ref:
        ref = Referral(
            code=f"REF-{secrets.token_hex(4).upper()}",
            idea_id=idea_id,
            referrer_id=user.id,
        )
        db.add(ref)
    db.add(IdeaEvent(idea_id=idea_id, user_id=user.id, event_type="share", referral_code=ref.code))
    db.commit()
    db.refresh(ref)
    return {
        "referral_code": ref.code,
        "share_path": f"/ideas/{idea_id}?ref={ref.code}",
        "clicks": ref.clicks,
        "verified_responses": ref.verified_responses,
    }


@router.get("/saved/mine")
def list_saved_ideas(
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
):
    saved_ids = [
        e.idea_id
        for e in db.query(IdeaEvent)
        .filter(IdeaEvent.user_id == user.id, IdeaEvent.event_type == "save")
        .order_by(IdeaEvent.created_at.desc())
        .all()
    ]
    ideas = db.query(Idea).filter(Idea.id.in_(saved_ids)).all() if saved_ids else []
    return {"items": [serialize_idea(db, i) for i in ideas], "total": len(ideas)}
