from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.ideas import serialize_idea
from app.core.deps import get_client_ip, require_moderator
from app.core.errors import AppError
from app.db.models import Idea, User
from app.db.session import get_db
from app.services.audit import record_audit
from app.services.idea_lifecycle import transition_idea_state
from app.services.idea_quality import check_prohibited_words, find_similar_ideas
from app.services.notifications import send_notification

router = APIRouter(prefix="/admin/moderation", tags=["admin-moderation"])


class ModerationDecisionRequest(BaseModel):
    decision: Literal["approve", "reject", "request_changes"]
    note: str | None = Field(default=None, max_length=1000)


@router.get("/ideas")
def list_moderation_queue(
    state: str = "submitted",
    page: int = 1,
    page_size: int = 20,
    _mod: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    q = db.query(Idea).filter(Idea.state == state)
    total = q.count()
    items = (
        q.order_by(Idea.submitted_at.asc().nullslast(), Idea.created_at.asc())
        .offset((max(1, page) - 1) * min(50, page_size))
        .limit(min(50, page_size))
        .all()
    )
    enriched = []
    for idea in items:
        row = serialize_idea(db, idea, include_private=True)
        row["copy_matches"] = find_similar_ideas(
            db, title=idea.title, problem=idea.problem, exclude_idea_id=idea.id
        )
        row["prohibited_hits"] = check_prohibited_words(db, idea.title, idea.problem, idea.solution)
        enriched.append(row)
    return {"items": enriched, "total": total, "page": page, "page_size": page_size}


@router.post("/ideas/{idea_id}/decision")
def moderate_idea(
    idea_id: int,
    payload: ModerationDecisionRequest,
    request: Request,
    mod: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    if payload.decision in ("reject", "request_changes") and not (payload.note or "").strip():
        raise AppError(
            code="NOTE_REQUIRED",
            message="Please provide a clear reason when rejecting or requesting changes.",
            status_code=status.HTTP_400_BAD_REQUEST,
            fields={"note": "Reason is required"},
        )

    now = datetime.now(UTC)
    if payload.decision == "approve":
        transition_idea_state(idea, "live")
        duration = idea.test_plan.duration_days if idea.test_plan else 14
        idea.voting_starts_at = now
        idea.voting_ends_at = now + timedelta(days=duration)
        notif_title = f"Your idea '{idea.title}' is now live!"
        notif_body = (
            f"Public voting is open for {duration} days. Share your idea link to gather responses."
        )
    elif payload.decision == "reject":
        transition_idea_state(idea, "rejected")
        notif_title = f"Idea not approved: {idea.title}"
        notif_body = f"Moderator note: {payload.note}"
    else:
        transition_idea_state(idea, "changes_requested")
        notif_title = f"Changes requested for '{idea.title}'"
        notif_body = f"Please update and resubmit. Moderator note: {payload.note}"

    idea.moderation_note = payload.note
    idea.moderated_by_id = mod.id
    idea.moderated_at = now

    founder = db.get(User, idea.founder_id)
    if founder:
        send_notification(
            db,
            user=founder,
            event_type=f"idea_{payload.decision}",
            title=notif_title,
            body=notif_body,
            link_url="/founder",
        )

    record_audit(
        db,
        mod.id,
        f"idea_moderation_{payload.decision}",
        "ideas",
        idea.id,
        {"note": payload.note, "new_state": idea.state},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(idea)
    return {"idea": serialize_idea(db, idea, include_private=True)}
