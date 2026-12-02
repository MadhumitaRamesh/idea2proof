from typing import Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import require_super_admin
from app.core.errors import AppError
from app.db.models import Plan, User
from app.db.session import get_db
from app.services.audit import record_audit

router = APIRouter(prefix="/plans", tags=["plans"])

DEFAULT_PLANS = [
    {
        "code": "basic",
        "name": "Basic",
        "description": "Validate your first product idea with Demand Score, Verdict, and Price Discovery Lab.",
        "price_inr": 199,
        "billing_days": 30,
        "max_active_ideas": 1,
        "max_variants": 2,
        "features_json": {
            "demand_score": True,
            "verdict": True,
            "price_lab": True,
            "risk_simulator": False,
            "pitch_pdf": False,
            "partner_visibility": False,
            "priority_review": False,
        },
        "sort_order": 1,
    },
    {
        "code": "pro",
        "name": "Pro",
        "description": "Full validation suite with Risk Simulator, Pitch Pack PDF, Partner visibility, and priority review.",
        "price_inr": 499,
        "billing_days": 30,
        "max_active_ideas": 5,
        "max_variants": 3,
        "features_json": {
            "demand_score": True,
            "verdict": True,
            "price_lab": True,
            "risk_simulator": True,
            "pitch_pdf": True,
            "partner_visibility": True,
            "priority_review": True,
        },
        "sort_order": 2,
    },
]


def ensure_default_plans(db: Session) -> None:
    existing = {p.code for p in db.query(Plan).all()}
    changed = False
    for item in DEFAULT_PLANS:
        if item["code"] not in existing:
            db.add(Plan(**item))
            changed = True
    if changed:
        db.commit()


class PlanUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = None
    price_inr: int | None = Field(default=None, ge=0)
    billing_days: int | None = Field(default=None, ge=1, le=365)
    max_active_ideas: int | None = Field(default=None, ge=1, le=50)
    max_variants: int | None = Field(default=None, ge=1, le=10)
    features_json: dict[str, Any] | None = None
    is_active: bool | None = None


def serialize_plan(p: Plan) -> dict:
    return {
        "id": p.id,
        "code": p.code,
        "name": p.name,
        "description": p.description,
        "price_inr": p.price_inr,
        "billing_days": p.billing_days,
        "max_active_ideas": p.max_active_ideas,
        "max_variants": p.max_variants,
        "features": p.features_json,
        "is_active": p.is_active,
        "sort_order": p.sort_order,
    }


@router.get("")
def list_plans(include_inactive: bool = False, db: Session = Depends(get_db)):
    ensure_default_plans(db)
    q = db.query(Plan)
    if not include_inactive:
        q = q.filter(Plan.is_active.is_(True))
    plans = q.order_by(Plan.sort_order.asc(), Plan.id.asc()).all()
    return {"items": [serialize_plan(p) for p in plans], "total": len(plans)}


@router.patch("/{plan_id}")
def update_plan(
    plan_id: int,
    payload: PlanUpdateRequest,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    plan = db.get(Plan, plan_id)
    if not plan:
        raise AppError(
            code="PLAN_NOT_FOUND", message="Plan not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(plan, field, val)
    record_audit(
        db, admin.id, "plan_updated", "plans", plan.id, payload.model_dump(exclude_none=True)
    )
    db.commit()
    db.refresh(plan)
    return {"plan": serialize_plan(plan)}
