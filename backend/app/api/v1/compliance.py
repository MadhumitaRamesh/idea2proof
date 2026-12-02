from datetime import date

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.deps import require_founder, require_super_admin
from app.core.errors import AppError
from app.db.models import ComplianceProgress, ComplianceRule, Document, Idea, User
from app.db.session import get_db
from app.services.audit import record_audit
from app.services.compliance import ensure_default_compliance_rules
from app.services.idea_lifecycle import ensure_default_categories

router = APIRouter(prefix="/compliance", tags=["compliance"])


class ComplianceProgressUpdate(BaseModel):
    is_checked: bool
    notes: str | None = Field(default=None, max_length=500)


class ComplianceRuleInput(BaseModel):
    category_id: int | None = None
    licence_name: str = Field(min_length=3, max_length=180)
    why_needed: str = Field(min_length=10)
    where_to_apply: str = Field(min_length=3, max_length=200)
    official_url: str = Field(min_length=8, max_length=500)
    typical_cost: str = Field(max_length=120)
    typical_time: str = Field(max_length=120)
    renewal_cycle: str = Field(max_length=120)
    source_url: str = Field(min_length=8, max_length=500)
    last_verified_date: date | None = None
    is_verified: bool = True
    is_mandatory: bool = True


def _serialize_rule(r: ComplianceRule) -> dict:
    return {
        "id": r.id,
        "category_id": r.category_id,
        "licence_name": r.licence_name,
        "why_needed": r.why_needed,
        "where_to_apply": r.where_to_apply,
        "official_url": r.official_url,
        "typical_cost": r.typical_cost,
        "typical_time": r.typical_time,
        "renewal_cycle": r.renewal_cycle,
        "source_url": r.source_url,
        "last_verified_date": r.last_verified_date.isoformat() if r.last_verified_date else None,
        "is_verified": r.is_verified,
        "verify_notice": None if r.is_verified else "Verify on the official site",
        "is_mandatory": r.is_mandatory,
    }


@router.get("/rules")
def list_compliance_rules(category_id: int | None = None, db: Session = Depends(get_db)):
    ensure_default_categories(db)
    ensure_default_compliance_rules(db)
    q = db.query(ComplianceRule)
    if category_id is not None:
        q = q.filter(
            or_(ComplianceRule.category_id.is_(None), ComplianceRule.category_id == category_id)
        )
    rules = q.order_by(ComplianceRule.sort_order.asc(), ComplianceRule.id.asc()).all()
    return {"items": [_serialize_rule(r) for r in rules], "total": len(rules)}


@router.get("/ideas/{idea_id}")
def get_idea_compliance_checklist(
    idea_id: int,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    ensure_default_categories(db)
    ensure_default_compliance_rules(db)

    rules = (
        db.query(ComplianceRule)
        .filter(
            or_(
                ComplianceRule.category_id.is_(None),
                ComplianceRule.category_id == idea.category_id,
            )
        )
        .order_by(ComplianceRule.sort_order.asc(), ComplianceRule.id.asc())
        .all()
    )
    progress_map = {
        p.rule_id: p
        for p in db.query(ComplianceProgress).filter(ComplianceProgress.idea_id == idea.id).all()
    }
    docs_by_rule: dict[int | None, list[Document]] = {}
    for d in (
        db.query(Document)
        .filter(Document.idea_id == idea.id)
        .order_by(Document.created_at.desc())
        .all()
    ):
        docs_by_rule.setdefault(d.rule_id, []).append(d)

    items = []
    for r in rules:
        prog = progress_map.get(r.id)
        r_docs = docs_by_rule.get(r.id, [])
        items.append(
            {
                **_serialize_rule(r),
                "is_checked": prog.is_checked if prog else False,
                "notes": prog.notes if prog else None,
                "documents": [
                    {
                        "id": d.id,
                        "doc_type": d.doc_type,
                        "original_name": d.original_name,
                        "mime_type": d.mime_type,
                        "size_bytes": d.size_bytes,
                        "status": d.status,
                        "reviewer_note": d.reviewer_note,
                        "created_at": d.created_at.isoformat(),
                    }
                    for d in r_docs
                ],
            }
        )
    return {"idea_id": idea.id, "idea_title": idea.title, "items": items}


@router.put("/ideas/{idea_id}/rules/{rule_id}")
def update_compliance_progress(
    idea_id: int,
    rule_id: int,
    payload: ComplianceProgressUpdate,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    rule = db.get(ComplianceRule, rule_id)
    if not rule:
        raise AppError(
            code="RULE_NOT_FOUND",
            message="Compliance rule not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    prog = (
        db.query(ComplianceProgress)
        .filter(ComplianceProgress.idea_id == idea_id, ComplianceProgress.rule_id == rule_id)
        .first()
    )
    if not prog:
        prog = ComplianceProgress(idea_id=idea_id, rule_id=rule_id)
        db.add(prog)
    prog.is_checked = payload.is_checked
    prog.notes = payload.notes
    db.commit()
    return {"updated": True, "is_checked": prog.is_checked}


@router.post("/rules", status_code=status.HTTP_201_CREATED)
def create_compliance_rule(
    payload: ComplianceRuleInput,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    rule = ComplianceRule(**payload.model_dump())
    db.add(rule)
    db.flush()
    record_audit(
        db,
        admin.id,
        "compliance_rule_created",
        "compliance_rules",
        rule.id,
        {"name": rule.licence_name},
    )
    db.commit()
    db.refresh(rule)
    return {"rule": _serialize_rule(rule)}
