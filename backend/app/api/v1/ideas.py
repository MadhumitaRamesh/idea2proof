from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_client_ip, get_optional_user, require_founder
from app.core.errors import AppError
from app.db.models import (
    Category,
    Idea,
    IdeaVariant,
    Pledge,
    Response,
    ScoreSnapshot,
    TestPlan,
    User,
)
from app.db.session import get_db
from app.services.audit import record_audit
from app.services.idea_lifecycle import (
    close_voting_early,
    ensure_default_categories,
    extend_voting_window,
    require_active_subscription_for_publish,
    slugify_title,
    transition_idea_state,
)
from app.services.idea_quality import compute_idea_proof_hash, evaluate_idea_quality
from app.services.pledge_service import resolve_pledges_on_close

router = APIRouter(prefix="/ideas", tags=["ideas"])


class VariantInput(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(min_length=5, max_length=600)
    price_inr: int | None = Field(default=None, ge=1)
    image_url: str | None = Field(default=None, max_length=500)


class TestPlanInput(BaseModel):
    vote_goal: int = Field(default=50, ge=10, le=10000)
    pledge_goal: int = Field(default=15, ge=1, le=5000)
    duration_days: Literal[7, 14, 30] = 14
    reward_offer_title: str | None = Field(default=None, max_length=160)
    reward_offer_description: str | None = Field(default=None, max_length=600)
    reward_offer_type: Literal["discount", "free_sample", "early_access"] = "discount"
    reward_top_n: int = Field(default=10, ge=1, le=500)


class IdeaCreateRequest(BaseModel):
    title: str = Field(min_length=4, max_length=180)
    category_slug: str
    problem: str = Field(min_length=1, max_length=3000)
    solution: str = Field(min_length=1, max_length=3000)
    target_age_bands: list[str] = Field(default_factory=list)
    target_cities: list[str] = Field(default_factory=list)
    listed_price_inr: int = Field(ge=1)
    video_url: str | None = Field(default=None, max_length=500)
    public_fields_json: dict[str, bool] = Field(
        default_factory=lambda: {
            "show_founder_name": True,
            "show_problem_details": True,
            "show_price": True,
            "show_video": True,
        }
    )
    variants: list[VariantInput] = Field(min_length=1, max_length=3)
    test_plan: TestPlanInput = Field(default_factory=TestPlanInput)


class IdeaUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=4, max_length=180)
    category_slug: str | None = None
    problem: str | None = Field(default=None, min_length=1, max_length=3000)
    solution: str | None = Field(default=None, min_length=1, max_length=3000)
    target_age_bands: list[str] | None = None
    target_cities: list[str] | None = None
    listed_price_inr: int | None = Field(default=None, ge=1)
    video_url: str | None = None
    public_fields_json: dict[str, bool] | None = None
    variants: list[VariantInput] | None = Field(default=None, min_length=1, max_length=3)
    test_plan: TestPlanInput | None = None


class ExtendRequest(BaseModel):
    extra_days: int = Field(ge=1, le=7)


class AdvanceStageRequest(BaseModel):
    target_state: Literal[
        "verdict_ready",
        "compliance",
        "documents_review",
        "funds_check",
        "funding",
        "launched",
        "archived",
    ]


def serialize_idea(db: Session, idea: Idea, *, include_private: bool = False) -> dict:
    resp_count = (
        db.query(Response)
        .filter(Response.idea_id == idea.id, Response.is_flagged.is_(False))
        .count()
    )
    pledge_count = (
        db.query(Pledge)
        .filter(
            Pledge.idea_id == idea.id,
            Pledge.status.in_(("pledged", "charge_pending", "charged_test")),
        )
        .count()
    )
    snap = (
        db.query(ScoreSnapshot)
        .filter(ScoreSnapshot.idea_id == idea.id)
        .order_by(ScoreSnapshot.computed_at.desc(), ScoreSnapshot.id.desc())
        .first()
    )
    pub = idea.public_fields_json or {}
    show_problem = include_private or pub.get("show_problem_details", True)
    show_video = include_private or pub.get("show_video", True)
    show_founder = include_private or pub.get("show_founder_name", True)

    return {
        "id": idea.id,
        "founder_id": idea.founder_id,
        "founder_name": idea.founder.full_name
        if (idea.founder and show_founder)
        else "Verified Founder",
        "category": {
            "id": idea.category.id,
            "slug": idea.category.slug,
            "name": idea.category.name,
        },
        "title": idea.title,
        "slug": idea.slug,
        "problem": idea.problem
        if show_problem
        else "Shared after partner introduction is accepted.",
        "solution": idea.solution,
        "target_age_bands": idea.target_age_bands,
        "target_cities": idea.target_cities,
        "listed_price_inr": idea.listed_price_inr,
        "video_url": idea.video_url if show_video else None,
        "state": idea.state,
        "public_fields": pub,
        "moderation_note": idea.moderation_note if include_private else None,
        "submitted_at": idea.submitted_at.isoformat() if idea.submitted_at else None,
        "proof_sha256": idea.proof_sha256,
        "voting_starts_at": idea.voting_starts_at.isoformat() if idea.voting_starts_at else None,
        "voting_ends_at": idea.voting_ends_at.isoformat() if idea.voting_ends_at else None,
        "extended_once": idea.extended_once,
        "closed_at": idea.closed_at.isoformat() if idea.closed_at else None,
        "is_demo": idea.is_demo,
        "variants": [
            {
                "id": v.id,
                "name": v.name,
                "description": v.description,
                "price_inr": v.price_inr or idea.listed_price_inr,
                "image_url": v.image_url,
                "sort_order": v.sort_order,
            }
            for v in idea.variants
        ],
        "media": [
            {
                "id": m.id,
                "url": f"/api/v1/media/ideas/{m.id}",
                "original_name": m.original_name,
                "mime_type": m.mime_type,
                "size_bytes": m.size_bytes,
            }
            for m in idea.media
        ],
        "test_plan": (
            {
                "vote_goal": idea.test_plan.vote_goal,
                "pledge_goal": idea.test_plan.pledge_goal,
                "duration_days": idea.test_plan.duration_days,
                "reward_offer_title": idea.test_plan.reward_offer_title,
                "reward_offer_description": idea.test_plan.reward_offer_description,
                "reward_offer_type": idea.test_plan.reward_offer_type,
                "reward_top_n": idea.test_plan.reward_top_n,
            }
            if idea.test_plan
            else None
        ),
        "stats": {
            "responses": resp_count,
            "pledges": pledge_count,
            "demand_score": float(snap.demand_score) if snap else None,
            "confidence": snap.confidence if snap else None,
            "verdict": snap.verdict if snap else None,
        },
        "created_at": idea.created_at.isoformat(),
        "updated_at": idea.updated_at.isoformat(),
    }


@router.get("/categories")
def list_categories(db: Session = Depends(get_db)):
    ensure_default_categories(db)
    cats = db.query(Category).order_by(Category.sort_order.asc()).all()
    return {
        "items": [
            {"id": c.id, "slug": c.slug, "name": c.name, "description": c.description} for c in cats
        ]
    }


@router.get("/mine")
def list_my_ideas(
    page: int = 1,
    page_size: int = 20,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    q = db.query(Idea).filter(Idea.founder_id == user.id)
    total = q.count()
    items = (
        q.order_by(Idea.updated_at.desc())
        .offset((max(1, page) - 1) * min(50, page_size))
        .limit(min(50, page_size))
        .all()
    )
    return {
        "items": [serialize_idea(db, i, include_private=True) for i in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_idea(
    payload: IdeaCreateRequest,
    request: Request,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    ensure_default_categories(db)
    cat = db.query(Category).filter(Category.slug == payload.category_slug).first()
    if not cat:
        raise AppError(
            code="INVALID_CATEGORY",
            message="Selected category does not exist.",
            status_code=status.HTTP_400_BAD_REQUEST,
            fields={"category_slug": "Invalid category"},
        )

    idea = Idea(
        founder_id=user.id,
        category_id=cat.id,
        title=payload.title.strip(),
        slug=slugify_title(payload.title),
        problem=payload.problem.strip(),
        solution=payload.solution.strip(),
        target_age_bands=payload.target_age_bands,
        target_cities=payload.target_cities,
        listed_price_inr=payload.listed_price_inr,
        video_url=payload.video_url,
        public_fields_json=payload.public_fields_json,
        state="draft",
    )
    db.add(idea)
    db.flush()

    for idx, v in enumerate(payload.variants):
        db.add(
            IdeaVariant(
                idea_id=idea.id,
                name=v.name.strip(),
                description=v.description.strip(),
                price_inr=v.price_inr,
                image_url=v.image_url,
                sort_order=idx,
            )
        )

    tp = payload.test_plan
    db.add(
        TestPlan(
            idea_id=idea.id,
            vote_goal=tp.vote_goal,
            pledge_goal=tp.pledge_goal,
            duration_days=tp.duration_days,
            reward_offer_title=tp.reward_offer_title,
            reward_offer_description=tp.reward_offer_description,
            reward_offer_type=tp.reward_offer_type,
            reward_top_n=tp.reward_top_n,
        )
    )
    record_audit(
        db, user.id, "idea_created", "ideas", idea.id, {"title": idea.title}, get_client_ip(request)
    )
    db.commit()
    db.refresh(idea)
    quality = evaluate_idea_quality(db, idea)
    return {"idea": serialize_idea(db, idea, include_private=True), "quality": quality}


@router.get("/{idea_id}")
def get_idea(
    idea_id: int,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    is_owner_or_admin = bool(
        user
        and (user.id == idea.founder_id or user.role in ("super_admin", "moderator", "verifier"))
    )
    if (
        idea.state in ("draft", "submitted", "changes_requested", "rejected")
        and not is_owner_or_admin
    ):
        raise AppError(
            code="IDEA_NOT_PUBLIC",
            message="This idea is not publicly available.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    data = serialize_idea(db, idea, include_private=is_owner_or_admin)
    if is_owner_or_admin:
        data["quality"] = evaluate_idea_quality(db, idea)
    return {"idea": data}


@router.patch("/{idea_id}")
def update_idea(
    idea_id: int,
    payload: IdeaUpdateRequest,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    if idea.state not in ("draft", "changes_requested", "rejected"):
        raise AppError(
            code="IDEA_LOCKED",
            message="Ideas can only be edited in draft, changes_requested, or rejected states.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if payload.category_slug:
        cat = db.query(Category).filter(Category.slug == payload.category_slug).first()
        if not cat:
            raise AppError(
                code="INVALID_CATEGORY",
                message="Invalid category.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        idea.category_id = cat.id

    for field in (
        "title",
        "problem",
        "solution",
        "target_age_bands",
        "target_cities",
        "listed_price_inr",
        "video_url",
        "public_fields_json",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(idea, field, val.strip() if isinstance(val, str) else val)

    if payload.variants is not None:
        db.query(IdeaVariant).filter(IdeaVariant.idea_id == idea.id).delete()
        for idx, v in enumerate(payload.variants):
            db.add(
                IdeaVariant(
                    idea_id=idea.id,
                    name=v.name.strip(),
                    description=v.description.strip(),
                    price_inr=v.price_inr,
                    image_url=v.image_url,
                    sort_order=idx,
                )
            )

    if payload.test_plan is not None:
        tp = payload.test_plan
        if idea.test_plan:
            idea.test_plan.vote_goal = tp.vote_goal
            idea.test_plan.pledge_goal = tp.pledge_goal
            idea.test_plan.duration_days = tp.duration_days
            idea.test_plan.reward_offer_title = tp.reward_offer_title
            idea.test_plan.reward_offer_description = tp.reward_offer_description
            idea.test_plan.reward_offer_type = tp.reward_offer_type
            idea.test_plan.reward_top_n = tp.reward_top_n
        else:
            db.add(TestPlan(idea_id=idea.id, **tp.model_dump()))

    db.commit()
    db.refresh(idea)
    return {
        "idea": serialize_idea(db, idea, include_private=True),
        "quality": evaluate_idea_quality(db, idea),
    }


@router.get("/{idea_id}/quality")
def check_idea_quality(
    idea_id: int,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    return evaluate_idea_quality(db, idea)


@router.post("/{idea_id}/submit")
def submit_idea_for_review(
    idea_id: int,
    request: Request,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )

    require_active_subscription_for_publish(db, user, idea)
    quality = evaluate_idea_quality(db, idea)
    if not quality["can_submit"]:
        raise AppError(
            code="QUALITY_CHECK_FAILED",
            message="Please resolve all hard quality errors before submitting.",
            status_code=status.HTTP_400_BAD_REQUEST,
            fields={e["field"]: e["message"] for e in quality["hard_errors"]},
        )

    transition_idea_state(idea, "submitted")
    idea.submitted_at = datetime.now(UTC)
    idea.proof_sha256 = compute_idea_proof_hash(idea)
    idea.moderation_note = None
    record_audit(
        db,
        user.id,
        "idea_submitted",
        "ideas",
        idea.id,
        {"proof_sha256": idea.proof_sha256},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(idea)
    return {"idea": serialize_idea(db, idea, include_private=True), "quality": quality}


@router.post("/{idea_id}/extend")
def extend_idea_voting(
    idea_id: int,
    payload: ExtendRequest,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    extend_voting_window(idea, payload.extra_days)
    db.commit()
    db.refresh(idea)
    return {"idea": serialize_idea(db, idea, include_private=True)}


@router.post("/{idea_id}/close")
def close_idea_voting(
    idea_id: int,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    close_voting_early(idea)
    pledge_resolution = resolve_pledges_on_close(db, idea)
    db.commit()
    db.refresh(idea)
    return {
        "idea": serialize_idea(db, idea, include_private=True),
        "pledge_resolution": pledge_resolution,
    }


@router.post("/{idea_id}/advance")
def advance_idea_stage(
    idea_id: int,
    payload: AdvanceStageRequest,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    transition_idea_state(idea, payload.target_state)
    record_audit(
        db, user.id, "idea_stage_advanced", "ideas", idea.id, {"state": payload.target_state}
    )
    db.commit()
    db.refresh(idea)
    return {"idea": serialize_idea(db, idea, include_private=True)}
