from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import require_founder
from app.core.errors import AppError
from app.db.models import CostBenchmark, FinancialPlan, Idea, ScoreSnapshot, User
from app.db.session import get_db
from app.services.financials import calculate_financial_plan, ensure_default_cost_benchmarks
from app.services.idea_lifecycle import ensure_default_categories

router = APIRouter(prefix="/financials", tags=["financials"])


class FinancialPlanInput(BaseModel):
    unit_ingredients_inr: float = Field(ge=0)
    unit_packaging_inr: float = Field(ge=0)
    unit_labour_inr: float = Field(ge=0)
    unit_transport_inr: float = Field(ge=0)
    setup_equipment_inr: float = Field(ge=0)
    setup_licences_inr: float = Field(ge=0)
    setup_design_inr: float = Field(ge=0)
    setup_marketing_inr: float = Field(ge=0)
    selling_price_inr: float = Field(gt=0)
    first_batch_units: int = Field(ge=10, le=100000)
    safety_buffer_pct: float = Field(default=20.0, ge=0, le=100)
    monthly_sales_estimate: int = Field(default=100, ge=1, le=100000)
    reach_estimate: int = Field(default=1000, ge=50, le=5000000)


def _serialize_fin(plan: FinancialPlan) -> dict:
    return {
        "id": plan.id,
        "idea_id": plan.idea_id,
        "unit_ingredients_inr": float(plan.unit_ingredients_inr),
        "unit_packaging_inr": float(plan.unit_packaging_inr),
        "unit_labour_inr": float(plan.unit_labour_inr),
        "unit_transport_inr": float(plan.unit_transport_inr),
        "setup_equipment_inr": float(plan.setup_equipment_inr),
        "setup_licences_inr": float(plan.setup_licences_inr),
        "setup_design_inr": float(plan.setup_design_inr),
        "setup_marketing_inr": float(plan.setup_marketing_inr),
        "selling_price_inr": float(plan.selling_price_inr),
        "first_batch_units": plan.first_batch_units,
        "safety_buffer_pct": float(plan.safety_buffer_pct),
        "monthly_sales_estimate": plan.monthly_sales_estimate,
        "unit_cost_inr": float(plan.unit_cost_inr),
        "unit_margin_inr": float(plan.unit_margin_inr),
        "break_even_units": plan.break_even_units,
        "first_batch_cost_inr": float(plan.first_batch_cost_inr),
        "total_needed_inr": float(plan.total_needed_inr),
        "payback_months": float(plan.payback_months) if plan.payback_months is not None else None,
        "reach_estimate": plan.reach_estimate,
    }


@router.get("/benchmarks")
def get_cost_benchmarks(category_id: int | None = None, db: Session = Depends(get_db)):
    ensure_default_categories(db)
    ensure_default_cost_benchmarks(db)
    q = db.query(CostBenchmark)
    if category_id is not None:
        q = q.filter(CostBenchmark.category_id == category_id)
    rows = q.order_by(CostBenchmark.cost_type.asc(), CostBenchmark.id.asc()).all()
    return {
        "notice": "Sample estimate, replace with real quotes",
        "items": [
            {
                "id": b.id,
                "category_id": b.category_id,
                "item_name": b.item_name,
                "cost_type": b.cost_type,
                "low_inr": b.low_inr,
                "typical_inr": b.typical_inr,
                "high_inr": b.high_inr,
                "unit_label": b.unit_label,
                "source_note": b.source_note,
                "verified_date": b.verified_date.isoformat() if b.verified_date else None,
                "is_sample": b.is_sample,
            }
            for b in rows
        ],
    }


@router.get("/{idea_id}")
def get_financial_plan(
    idea_id: int,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    ensure_default_cost_benchmarks(db)
    plan = db.query(FinancialPlan).filter(FinancialPlan.idea_id == idea_id).first()
    snap = (
        db.query(ScoreSnapshot)
        .filter(ScoreSnapshot.idea_id == idea_id)
        .order_by(ScoreSnapshot.computed_at.desc())
        .first()
    )
    suggested_price = (
        snap.price_lab_json.get("opp")
        if (snap and snap.price_lab_json and snap.price_lab_json.get("opp"))
        else idea.listed_price_inr
    )
    benchmarks = db.query(CostBenchmark).filter(CostBenchmark.category_id == idea.category_id).all()
    return {
        "idea_id": idea.id,
        "suggested_selling_price_inr": suggested_price,
        "plan": _serialize_fin(plan) if plan else None,
        "benchmarks": [
            {
                "id": b.id,
                "item_name": b.item_name,
                "cost_type": b.cost_type,
                "low_inr": b.low_inr,
                "typical_inr": b.typical_inr,
                "high_inr": b.high_inr,
                "unit_label": b.unit_label,
                "source_note": b.source_note,
                "is_sample": b.is_sample,
            }
            for b in benchmarks
        ],
    }


@router.put("/{idea_id}")
def upsert_financial_plan(
    idea_id: int,
    payload: FinancialPlanInput,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    calc = calculate_financial_plan(
        unit_ingredients_inr=payload.unit_ingredients_inr,
        unit_packaging_inr=payload.unit_packaging_inr,
        unit_labour_inr=payload.unit_labour_inr,
        unit_transport_inr=payload.unit_transport_inr,
        setup_equipment_inr=payload.setup_equipment_inr,
        setup_licences_inr=payload.setup_licences_inr,
        setup_design_inr=payload.setup_design_inr,
        setup_marketing_inr=payload.setup_marketing_inr,
        selling_price_inr=payload.selling_price_inr,
        first_batch_units=payload.first_batch_units,
        safety_buffer_pct=payload.safety_buffer_pct,
        monthly_sales_estimate=payload.monthly_sales_estimate,
    )

    plan = db.query(FinancialPlan).filter(FinancialPlan.idea_id == idea_id).first()
    if not plan:
        plan = FinancialPlan(idea_id=idea_id)
        db.add(plan)

    for k, v in payload.model_dump().items():
        setattr(plan, k, v)
    plan.unit_cost_inr = calc["unit_cost_inr"]
    plan.unit_margin_inr = calc["unit_margin_inr"]
    plan.break_even_units = calc["break_even_units"]
    plan.first_batch_cost_inr = calc["first_batch_cost_inr"]
    plan.total_needed_inr = calc["total_needed_inr"]
    plan.payback_months = calc["payback_months"]

    db.commit()
    db.refresh(plan)
    return {"plan": _serialize_fin(plan)}
