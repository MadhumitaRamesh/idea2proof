import csv
import io
import random
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import (
    get_client_ip,
    require_any_admin,
    require_moderator,
    require_super_admin,
    require_verifier,
)
from app.core.errors import AppError
from app.db.models import (
    AuditLog,
    CostBenchmark,
    FinancialPlan,
    FounderProfile,
    FraudFlag,
    FundCheck,
    Idea,
    PanRecord,
    Partner,
    Perk,
    PitchPack,
    Response,
    ScoreSnapshot,
    User,
)
from app.db.session import get_db
from app.seed.seeder import _populate_synthetic_responses, seed_database
from app.services.audit import record_audit
from app.services.notifications import send_notification
from app.services.pledge_service import resolve_pledges_on_close
from app.services.scoring import recompute_and_store_snapshot

router = APIRouter(prefix="/admin", tags=["admin"])


class ReviewDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    note: str | None = Field(default=None, max_length=500)


class FraudResolveRequest(BaseModel):
    decision: Literal["cleared", "confirmed"]
    freeze_user: bool = False


class FreezeUserRequest(BaseModel):
    freeze: bool
    reason: str = Field(min_length=3, max_length=300)


class PerkCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=140)
    description: str = Field(min_length=5)
    points_cost: int = Field(ge=10)
    stock: int = Field(ge=0)


class BenchmarkUpdateRequest(BaseModel):
    low_inr: int = Field(ge=0)
    typical_inr: int = Field(ge=0)
    high_inr: int = Field(ge=0)
    source_note: str = Field(min_length=3, max_length=255)
    is_sample: bool = False


class SyntheticBatchRequest(BaseModel):
    count: int = Field(default=25, ge=1, le=100)
    profile: Literal["go", "tweak", "stop"] = "go"


@router.get("/public-stats")
def public_platform_stats(db: Session = Depends(get_db)):
    row = db.execute(text("SELECT * FROM v_admin_analytics")).mappings().first()
    if not row:
        return {
            "ideas_tested": 0,
            "live_ideas": 0,
            "verified_responses": 0,
            "pledges_made": 0,
            "approved_partners": 0,
        }
    return {
        "ideas_tested": int(row["total_ideas"]),
        "live_ideas": int(row["live_ideas"]),
        "verified_responses": int(row["total_responses"]),
        "pledges_made": int(row["active_pledges"]),
        "approved_partners": int(row["approved_partners"]),
    }


@router.get("/analytics")
def admin_analytics(
    _admin: User = Depends(require_any_admin),
    db: Session = Depends(get_db),
):
    row = dict(db.execute(text("SELECT * FROM v_admin_analytics")).mappings().first() or {})

    # Latest verdict split per idea
    verdict_counts = {"Go": 0, "Tweak": 0, "Stop": 0, "Not enough data yet": 0}
    ideas = db.query(Idea).all()
    for idea in ideas:
        snap = (
            db.query(ScoreSnapshot)
            .filter(ScoreSnapshot.idea_id == idea.id)
            .order_by(ScoreSnapshot.computed_at.desc(), ScoreSnapshot.id.desc())
            .first()
        )
        v = snap.verdict if snap else "Not enough data yet"
        verdict_counts[v] = verdict_counts.get(v, 0) + 1

    # Conversion across 6 gates
    total_founders = max(1, int(row.get("total_founders", 0)))
    g1 = db.query(FounderProfile).filter(FounderProfile.verification_status == "approved").count()
    g2 = db.query(Idea).filter(Idea.state != "draft").count()
    g3 = verdict_counts.get("Go", 0)
    g4 = db.query(FinancialPlan).count()
    g5 = db.query(FundCheck.idea_id).distinct().count()
    g6 = db.query(PitchPack).filter(PitchPack.funding_readiness_score >= 75).count()

    return {
        "overview": {k: int(v or 0) for k, v in row.items()},
        "verdict_split": verdict_counts,
        "gate_conversion": [
            {
                "gate": "1. Identity Verified",
                "count": g1,
                "pct_of_founders": round(g1 / total_founders * 100, 1),
            },
            {"gate": "2. Idea Submitted/Live", "count": g2},
            {"gate": "3. Go Verdict", "count": g3},
            {"gate": "4. Financial Plan", "count": g4},
            {"gate": "5. Funds Checked", "count": g5},
            {"gate": "6. Partner Ready (75+)", "count": g6},
        ],
    }


@router.get("/founders")
def list_founder_verification_queue(
    status_filter: str = "pending",
    page: int = 1,
    page_size: int = 20,
    _verifier: User = Depends(require_verifier),
    db: Session = Depends(get_db),
):
    q = db.query(FounderProfile)
    if status_filter != "all":
        q = q.filter(FounderProfile.verification_status == status_filter)
    total = q.count()
    profiles = (
        q.order_by(FounderProfile.updated_at.desc())
        .offset((max(1, page) - 1) * min(50, page_size))
        .limit(min(50, page_size))
        .all()
    )
    items = []
    for p in profiles:
        u = db.get(User, p.user_id)
        pan = db.query(PanRecord).filter(PanRecord.founder_profile_id == p.id).first()
        items.append(
            {
                "profile_id": p.id,
                "user_id": p.user_id,
                "full_name": u.full_name if u else "",
                "email": u.email if u else "",
                "business_name": p.business_name,
                "city": p.city,
                "gstin": p.gstin,
                "verification_status": p.verification_status,
                "pan_masked": pan.pan_masked if pan else None,
                "name_on_pan": pan.name_on_pan if pan else None,
                "name_match_score": float(pan.name_match_score) if pan else None,
                "has_card_upload": bool(pan and pan.card_file_path),
            }
        )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.post("/founders/{profile_id}/decision")
def decide_founder_verification(
    profile_id: int,
    payload: ReviewDecision,
    request: Request,
    verifier: User = Depends(require_verifier),
    db: Session = Depends(get_db),
):
    p = db.get(FounderProfile, profile_id)
    if not p:
        raise AppError(
            code="NOT_FOUND",
            message="Founder profile not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    now = datetime.now(UTC)
    p.verification_status = payload.decision
    p.rejection_reason = payload.note if payload.decision == "rejected" else None
    p.verified_by_id = verifier.id
    p.verified_at = now
    if p.pan_record:
        p.pan_record.admin_status = payload.decision
        p.pan_record.admin_note = payload.note
        p.pan_record.reviewed_by_id = verifier.id
        p.pan_record.reviewed_at = now

    founder = db.get(User, p.user_id)
    if founder:
        send_notification(
            db,
            user=founder,
            event_type=f"identity_{payload.decision}",
            title=f"Founder identity {payload.decision}",
            body=payload.note or f"Your PAN identity verification is now {payload.decision}.",
            link_url="/settings",
        )
    record_audit(
        db,
        verifier.id,
        f"founder_identity_{payload.decision}",
        "founder_profiles",
        p.id,
        {"note": payload.note},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"profile_id": p.id, "verification_status": p.verification_status}


@router.get("/partners")
def list_partners_queue(
    status_filter: str = "pending",
    page: int = 1,
    page_size: int = 20,
    _admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    q = db.query(Partner)
    if status_filter != "all":
        q = q.filter(Partner.approval_status == status_filter)
    total = q.count()
    rows = (
        q.order_by(Partner.created_at.desc())
        .offset((max(1, page) - 1) * min(50, page_size))
        .limit(min(50, page_size))
        .all()
    )
    items = []
    for p in rows:
        u = db.get(User, p.user_id)
        items.append(
            {
                "partner_id": p.id,
                "user_id": p.user_id,
                "contact_name": u.full_name if u else "",
                "contact_email": u.email if u else "",
                "org_name": p.org_name,
                "partner_type": p.partner_type,
                "website": p.website,
                "approval_status": p.approval_status,
                "created_at": p.created_at.isoformat(),
            }
        )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.post("/partners/{partner_id}/decision")
def decide_partner_approval(
    partner_id: int,
    payload: ReviewDecision,
    request: Request,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    p = db.get(Partner, partner_id)
    if not p:
        raise AppError(
            code="NOT_FOUND", message="Partner not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    p.approval_status = payload.decision
    p.rejection_reason = payload.note if payload.decision == "rejected" else None
    p.approved_by_id = admin.id
    p.approved_at = datetime.now(UTC)

    pu = db.get(User, p.user_id)
    if pu:
        send_notification(
            db,
            user=pu,
            event_type=f"partner_{payload.decision}",
            title=f"Partner account {payload.decision}",
            body=payload.note or f"{p.org_name} has been {payload.decision} on Idea2Proof.",
            link_url="/partner",
        )
    record_audit(
        db,
        admin.id,
        f"partner_{payload.decision}",
        "partners",
        p.id,
        {"org_name": p.org_name, "note": payload.note},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"partner_id": p.id, "approval_status": p.approval_status}


@router.get("/fraud")
def list_fraud_flags(
    status_filter: str = "open",
    page: int = 1,
    page_size: int = 20,
    _mod: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    q = db.query(FraudFlag)
    if status_filter != "all":
        q = q.filter(FraudFlag.status == status_filter)
    total = q.count()
    flags = (
        q.order_by(FraudFlag.created_at.desc())
        .offset((max(1, page) - 1) * min(50, page_size))
        .limit(min(50, page_size))
        .all()
    )
    return {
        "items": [
            {
                "id": f.id,
                "user_id": f.user_id,
                "idea_id": f.idea_id,
                "response_id": f.response_id,
                "device_fingerprint": f.device_fingerprint,
                "reason_code": f.reason_code,
                "details": f.details,
                "status": f.status,
                "created_at": f.created_at.isoformat(),
            }
            for f in flags
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/fraud/{flag_id}/resolve")
def resolve_fraud_flag(
    flag_id: int,
    payload: FraudResolveRequest,
    request: Request,
    mod: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    flag = db.get(FraudFlag, flag_id)
    if not flag:
        raise AppError(
            code="NOT_FOUND", message="Fraud flag not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    flag.status = payload.decision
    flag.resolved_by_id = mod.id
    flag.resolved_at = datetime.now(UTC)

    if flag.response_id:
        resp = db.get(Response, flag.response_id)
        if resp:
            if payload.decision == "cleared":
                resp.is_flagged = False
                resp.trust_weight = 1.0
            else:
                resp.is_flagged = True
                resp.trust_weight = 0.0

    if payload.freeze_user and flag.user_id:
        u = db.get(User, flag.user_id)
        if u and u.role != "super_admin":
            u.is_frozen = True

    record_audit(
        db,
        mod.id,
        f"fraud_{payload.decision}",
        "fraud_flags",
        flag.id,
        {"freeze_user": payload.freeze_user},
        ip_address=get_client_ip(request),
    )
    db.commit()

    if flag.idea_id:
        recompute_and_store_snapshot(db, flag.idea_id)

    return {"flag_id": flag.id, "status": flag.status}


@router.post("/users/{user_id}/freeze")
def toggle_freeze_user(
    user_id: int,
    payload: FreezeUserRequest,
    request: Request,
    mod: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    u = db.get(User, user_id)
    if not u or u.role == "super_admin":
        raise AppError(
            code="INVALID_TARGET",
            message="User cannot be modified.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    u.is_frozen = payload.freeze
    record_audit(
        db,
        mod.id,
        "user_frozen" if payload.freeze else "user_unfrozen",
        "users",
        u.id,
        {"reason": payload.reason},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"user_id": u.id, "is_frozen": u.is_frozen}


@router.post("/perks", status_code=status.HTTP_201_CREATED)
def create_perk(
    payload: PerkCreateRequest,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    perk = Perk(**payload.model_dump(), is_active=True)
    db.add(perk)
    db.flush()
    record_audit(db, admin.id, "perk_created", "perks", perk.id, {"title": perk.title})
    db.commit()
    db.refresh(perk)
    return {"id": perk.id, "title": perk.title}


@router.patch("/benchmarks/{benchmark_id}")
def update_cost_benchmark(
    benchmark_id: int,
    payload: BenchmarkUpdateRequest,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    b = db.get(CostBenchmark, benchmark_id)
    if not b:
        raise AppError(
            code="NOT_FOUND", message="Benchmark not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    b.low_inr = payload.low_inr
    b.typical_inr = payload.typical_inr
    b.high_inr = payload.high_inr
    b.source_note = payload.source_note
    b.is_sample = payload.is_sample
    b.verified_date = datetime.now(UTC).date()
    record_audit(db, admin.id, "benchmark_updated", "cost_benchmarks", b.id, payload.model_dump())
    db.commit()
    return {"id": b.id, "source_note": b.source_note}


@router.get("/audit-log")
def list_audit_log(
    action: str | None = None,
    entity_type: str | None = None,
    page: int = 1,
    page_size: int = 30,
    _admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action.ilike(f"%{action}%"))
    if entity_type:
        q = q.filter(AuditLog.entity_type == entity_type)
    total = q.count()
    rows = (
        q.order_by(AuditLog.created_at.desc())
        .offset((max(1, page) - 1) * min(100, page_size))
        .limit(min(100, page_size))
        .all()
    )
    return {
        "items": [
            {
                "id": a.id,
                "actor_user_id": a.actor_user_id,
                "action": a.action,
                "entity_type": a.entity_type,
                "entity_id": a.entity_id,
                "details": a.details_json,
                "ip_address": a.ip_address,
                "created_at": a.created_at.isoformat(),
            }
            for a in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/audit-log/export.csv")
def export_audit_log_csv(
    _admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(2000).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "created_at",
            "actor_user_id",
            "action",
            "entity_type",
            "entity_id",
            "ip_address",
            "details",
        ]
    )
    for a in rows:
        writer.writerow(
            [
                a.id,
                a.created_at.isoformat(),
                a.actor_user_id or "",
                a.action,
                a.entity_type,
                a.entity_id or "",
                a.ip_address or "",
                str(a.details_json),
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=idea2proof_audit_log.csv"},
    )


def _require_non_prod() -> None:
    if get_settings().is_production:
        raise AppError(
            code="DEMO_TOOLS_DISABLED",
            message="Demo tools are disabled in production.",
            status_code=status.HTTP_403_FORBIDDEN,
        )


@router.post("/demo/ideas/{idea_id}/fast-forward")
def demo_fast_forward_idea(
    idea_id: int,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    _require_non_prod()
    idea = db.get(Idea, idea_id)
    if not idea:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    now = datetime.now(UTC)
    idea.voting_ends_at = now
    idea.closed_at = now
    idea.state = "verdict_ready"
    pledge_res = resolve_pledges_on_close(db, idea)
    snap = recompute_and_store_snapshot(db, idea.id)
    record_audit(db, admin.id, "demo_fast_forward", "ideas", idea.id, {"verdict": snap.verdict})
    db.commit()
    return {
        "idea_id": idea.id,
        "state": idea.state,
        "verdict": snap.verdict,
        "demand_score": float(snap.demand_score),
        "pledge_resolution": pledge_res,
        "sandbox": True,
    }


@router.post("/demo/ideas/{idea_id}/synthetic-responses")
def demo_add_synthetic_responses(
    idea_id: int,
    payload: SyntheticBatchRequest,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    _require_non_prod()
    idea = db.get(Idea, idea_id)
    if not idea or idea.state != "live":
        raise AppError(
            code="IDEA_NOT_LIVE",
            message="Synthetic responses can only be added to a live idea.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    voters = db.query(User).filter(User.role == "voter").all()
    existing_uids = {
        r[0] for r in db.query(Response.user_id).filter(Response.idea_id == idea.id).all()
    }
    unused = [v for v in voters if v.id not in existing_uids]
    if len(unused) < payload.count:
        seed_database(db, voter_count=len(voters) + (payload.count - len(unused)) + 5)
        voters = db.query(User).filter(User.role == "voter").all()

    added = _populate_synthetic_responses(
        db,
        idea=idea,
        voters=voters,
        count=payload.count,
        profile=payload.profile,
        rng=random.Random(idea.id + payload.count),
    )
    snap = recompute_and_store_snapshot(db, idea.id)
    record_audit(
        db,
        admin.id,
        "demo_synthetic_batch",
        "ideas",
        idea.id,
        {"added": added, "profile": payload.profile},
    )
    db.commit()
    return {
        "added": added,
        "demand_score": float(snap.demand_score),
        "verdict": snap.verdict,
        "confidence": snap.confidence,
        "sandbox": True,
    }


@router.post("/demo/reset")
def demo_reset_all(
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    _require_non_prod()
    summary = seed_database(db, reset_demo=True, voter_count=300)
    record_audit(db, admin.id, "demo_reset", "system", "demo", summary)
    db.commit()
    return {"reset": True, "summary": summary, "sandbox": True}
