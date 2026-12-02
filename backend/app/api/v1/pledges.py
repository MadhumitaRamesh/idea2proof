from datetime import UTC, datetime

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_voter_or_founder
from app.core.errors import AppError
from app.db.models import Idea, Pledge, User
from app.db.session import get_db

router = APIRouter(prefix="/pledges", tags=["pledges"])


@router.get("/mine")
def list_my_pledges(
    page: int = 1,
    page_size: int = 20,
    user: User = Depends(require_voter_or_founder),
    db: Session = Depends(get_db),
):
    q = db.query(Pledge).filter(Pledge.user_id == user.id)
    total = q.count()
    rows = (
        q.order_by(Pledge.created_at.desc())
        .offset((max(1, page) - 1) * min(50, page_size))
        .limit(min(50, page_size))
        .all()
    )
    ideas = {i.id: i for i in db.query(Idea).filter(Idea.id.in_([p.idea_id for p in rows])).all()}
    return {
        "notice": "A pledge is a non-binding promise to buy. No real money moves for pledges in this build.",
        "items": [
            {
                "id": p.id,
                "idea_id": p.idea_id,
                "idea_title": ideas[p.idea_id].title
                if p.idea_id in ideas
                else f"Idea #{p.idea_id}",
                "quantity": p.quantity,
                "unit_price_inr": p.unit_price_inr,
                "total_inr": p.total_inr,
                "status": p.status,
                "created_at": p.created_at.isoformat(),
            }
            for p in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/{pledge_id}/cancel")
def cancel_pledge(
    pledge_id: int,
    user: User = Depends(require_voter_or_founder),
    db: Session = Depends(get_db),
):
    pledge = db.execute(
        select(Pledge).where(Pledge.id == pledge_id, Pledge.user_id == user.id).with_for_update()
    ).scalar_one_or_none()
    if not pledge:
        raise AppError(
            code="PLEDGE_NOT_FOUND",
            message="Pledge not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if pledge.status not in ("pledged", "charge_pending"):
        raise AppError(
            code="CANNOT_CANCEL",
            message=f"Pledge in state '{pledge.status}' cannot be cancelled.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    pledge.status = "cancelled"
    pledge.status_updated_at = datetime.now(UTC)
    db.commit()
    return {"cancelled": True, "status": pledge.status}


@router.post("/{pledge_id}/confirm-test-charge")
def confirm_test_charge(
    pledge_id: int,
    user: User = Depends(require_voter_or_founder),
    db: Session = Depends(get_db),
):
    pledge = db.execute(
        select(Pledge).where(Pledge.id == pledge_id, Pledge.user_id == user.id).with_for_update()
    ).scalar_one_or_none()
    if not pledge or pledge.status != "charge_pending":
        raise AppError(
            code="NOT_CHARGE_PENDING",
            message="Only charge_pending pledges can be confirmed in test mode.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    pledge.status = "charged_test"
    pledge.status_updated_at = datetime.now(UTC)
    db.commit()
    return {
        "confirmed": True,
        "status": pledge.status,
        "sandbox": True,
        "notice": "Test mode confirmation only — no real money was charged.",
    }
