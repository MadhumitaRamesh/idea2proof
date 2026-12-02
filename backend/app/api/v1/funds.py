from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import require_founder
from app.core.errors import AppError
from app.db.models import FinancialPlan, FundCheck, Idea, User
from app.db.session import get_db
from app.integrations.funds import execute_funds_check

router = APIRouter(prefix="/funds", tags=["funds"])


class FundsCheckRequest(BaseModel):
    mode: Literal["self_declared", "aa_mock", "aa_provider"] = "self_declared"
    available_amount_inr: float | None = Field(default=None, ge=0)
    consent_id: str | None = Field(default=None, max_length=120)


@router.get("/ideas/{idea_id}")
def get_idea_funds_status(
    idea_id: int,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    fin = db.query(FinancialPlan).filter(FinancialPlan.idea_id == idea.id).first()
    latest = (
        db.query(FundCheck)
        .filter(FundCheck.idea_id == idea.id)
        .order_by(FundCheck.checked_at.desc(), FundCheck.id.desc())
        .first()
    )
    settings = get_settings()
    needed = float(fin.total_needed_inr) if fin else 0.0
    return {
        "idea_id": idea.id,
        "default_mode": settings.funds_mode,
        "needed_amount_inr": needed,
        "latest_check": (
            {
                "id": latest.id,
                "mode": latest.mode,
                "available_amount_inr": float(latest.available_amount_inr),
                "needed_amount_inr": float(latest.needed_amount_inr),
                "funding_gap_inr": float(latest.funding_gap_inr),
                "consent_id": latest.consent_id,
                "label": latest.label,
                "sandbox": latest.mode == "aa_mock",
                "checked_at": latest.checked_at.isoformat(),
            }
            if latest
            else None
        ),
    }


@router.post("/ideas/{idea_id}/check", status_code=status.HTTP_201_CREATED)
def run_idea_funds_check(
    idea_id: int,
    payload: FundsCheckRequest,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    fin = db.query(FinancialPlan).filter(FinancialPlan.idea_id == idea.id).first()
    needed = Decimal(str(fin.total_needed_inr)) if fin else Decimal("0")

    result = execute_funds_check(
        mode=payload.mode,
        declared_amount_inr=payload.available_amount_inr,
        consent_id=payload.consent_id,
    )
    avail = result["available_amount_inr"]
    gap = max(Decimal("0"), needed - avail)

    check = FundCheck(
        idea_id=idea.id,
        founder_id=user.id,
        mode=result["mode"],
        available_amount_inr=avail,
        needed_amount_inr=needed,
        funding_gap_inr=gap,
        consent_id=result["consent_id"],
        label=result["label"],
    )
    db.add(check)
    db.commit()
    db.refresh(check)
    return {
        "check": {
            "id": check.id,
            "mode": check.mode,
            "available_amount_inr": float(check.available_amount_inr),
            "needed_amount_inr": float(check.needed_amount_inr),
            "funding_gap_inr": float(check.funding_gap_inr),
            "consent_id": check.consent_id,
            "label": check.label,
            "sandbox": result.get("sandbox", False),
            "checked_at": check.checked_at.isoformat(),
        }
    }
