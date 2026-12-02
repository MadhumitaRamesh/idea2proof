import math
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import Category, CostBenchmark

SAMPLE_BENCHMARKS = [
    ("food-and-beverage", "Core ingredients / raw material", "unit", 45, 75, 130, "per pack"),
    ("food-and-beverage", "Food-grade jars / pouches & labels", "unit", 18, 32, 55, "per pack"),
    ("food-and-beverage", "Kitchen prep & packing labour", "unit", 12, 22, 40, "per pack"),
    ("food-and-beverage", "Shipping & courier delivery", "unit", 35, 55, 85, "per order"),
    (
        "food-and-beverage",
        "Small-batch equipment / co-packer deposit",
        "setup",
        25000,
        60000,
        150000,
        "one-time",
    ),
    (
        "food-and-beverage",
        "FSSAI, Udyam & packaging design",
        "setup",
        8000,
        18000,
        40000,
        "one-time",
    ),
    ("bakery", "Specialty flour, jaggery & butter", "unit", 50, 85, 140, "per box"),
    ("bakery", "Airtight box & moisture-barrier wrap", "unit", 20, 35, 60, "per box"),
    ("bakery", "Commercial oven / baking trays deposit", "setup", 30000, 75000, 180000, "one-time"),
    ("cosmetics", "Botanical extracts & base formulation", "unit", 60, 110, 200, "per bottle"),
    ("cosmetics", "Amber glass bottle & pump", "unit", 35, 55, 95, "per bottle"),
    (
        "cosmetics",
        "Lab stability testing & cosmetics licence prep",
        "setup",
        35000,
        85000,
        200000,
        "one-time",
    ),
    (
        "handmade-and-craft",
        "Artisan raw material (clay/fabric/wood)",
        "unit",
        80,
        160,
        320,
        "per piece",
    ),
    ("handmade-and-craft", "Protective corrugated gift packaging", "unit", 30, 55, 95, "per piece"),
    (
        "handmade-and-craft",
        "Tools, moulds & studio setup",
        "setup",
        20000,
        45000,
        120000,
        "one-time",
    ),
    ("apparel", "Fabric, stitching & finishing", "unit", 220, 380, 650, "per garment"),
    ("electronics", "PCB, enclosure & assembly", "unit", 450, 900, 1800, "per unit"),
]


def ensure_default_cost_benchmarks(db: Session) -> None:
    if db.query(CostBenchmark).count() > 0:
        return
    cats = {c.slug: c.id for c in db.query(Category).all()}
    for slug, name, ctype, low, typ, high, label in SAMPLE_BENCHMARKS:
        db.add(
            CostBenchmark(
                category_id=cats.get(slug),
                item_name=name,
                cost_type=ctype,
                low_inr=low,
                typical_inr=typ,
                high_inr=high,
                unit_label=label,
                source_note="Sample estimate, replace with real quotes",
                verified_date=date.today(),
                is_sample=True,
            )
        )
    db.commit()


def calculate_financial_plan(
    *,
    unit_ingredients_inr: float,
    unit_packaging_inr: float,
    unit_labour_inr: float,
    unit_transport_inr: float,
    setup_equipment_inr: float,
    setup_licences_inr: float,
    setup_design_inr: float,
    setup_marketing_inr: float,
    selling_price_inr: float,
    first_batch_units: int,
    safety_buffer_pct: float = 20.0,
    monthly_sales_estimate: int = 100,
) -> dict[str, Any]:
    unit_cost = unit_ingredients_inr + unit_packaging_inr + unit_labour_inr + unit_transport_inr
    unit_margin = selling_price_inr - unit_cost
    setup_total = setup_equipment_inr + setup_licences_inr + setup_design_inr + setup_marketing_inr
    first_batch_cost = unit_cost * first_batch_units
    subtotal = setup_total + first_batch_cost
    buffer_amount = subtotal * (safety_buffer_pct / 100.0)
    total_needed = subtotal + buffer_amount

    if unit_margin > 0:
        break_even_units = math.ceil(setup_total / unit_margin) if setup_total > 0 else 0
        monthly_profit = unit_margin * max(1, monthly_sales_estimate)
        payback_months = round(total_needed / monthly_profit, 2)
    else:
        break_even_units = None
        payback_months = None

    return {
        "unit_cost_inr": Decimal(f"{unit_cost:.2f}"),
        "unit_margin_inr": Decimal(f"{unit_margin:.2f}"),
        "setup_total_inr": Decimal(f"{setup_total:.2f}"),
        "first_batch_cost_inr": Decimal(f"{first_batch_cost:.2f}"),
        "buffer_amount_inr": Decimal(f"{buffer_amount:.2f}"),
        "total_needed_inr": Decimal(f"{total_needed:.2f}"),
        "break_even_units": break_even_units,
        "payback_months": Decimal(f"{payback_months:.2f}") if payback_months is not None else None,
        "margin_pct": round((unit_margin / selling_price_inr) * 100.0, 1)
        if selling_price_inr > 0
        else 0.0,
    }
