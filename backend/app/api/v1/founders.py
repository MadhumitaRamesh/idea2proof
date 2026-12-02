from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.core.deps import get_client_ip, require_founder
from app.core.errors import AppError
from app.core.security import decrypt_field, encrypt_field, validate_gstin
from app.db.models import (
    Document,
    FinancialPlan,
    FounderProfile,
    FundCheck,
    Idea,
    PanRecord,
    PitchPack,
    ScoreSnapshot,
    Subscription,
    User,
)
from app.db.session import get_db
from app.integrations.pan import verify_pan_via_provider
from app.schemas.auth import FounderProfileUpdate, GstinSubmitRequest, PanSubmitRequest
from app.services.audit import record_audit
from app.services.file_storage import save_validated_file

router = APIRouter(prefix="/founders", tags=["founders"])


def _ensure_founder_profile(db: Session, user: User) -> FounderProfile:
    profile = db.query(FounderProfile).filter(FounderProfile.user_id == user.id).first()
    if not profile:
        profile = FounderProfile(
            user_id=user.id, city=user.city, state=user.state, gender=user.gender
        )
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def _serialize_founder_profile(profile: FounderProfile) -> dict:
    pan = profile.pan_record
    return {
        "id": profile.id,
        "user_id": profile.user_id,
        "business_name": profile.business_name,
        "business_stage": profile.business_stage,
        "city": profile.city,
        "state": profile.state,
        "gender": profile.gender,
        "category_tag": profile.category_tag,
        "gstin": profile.gstin,
        "gstin_verified": profile.gstin_verified,
        "verification_status": profile.verification_status,
        "rejection_reason": profile.rejection_reason,
        "verified_at": profile.verified_at.isoformat() if profile.verified_at else None,
        "pan": (
            {
                "pan_masked": pan.pan_masked,
                "holder_type": pan.holder_type,
                "name_on_pan": pan.name_on_pan,
                "name_match_score": float(pan.name_match_score),
                "verification_mode": pan.verification_mode,
                "provider_status": pan.provider_status,
                "has_card_upload": bool(pan.card_file_path),
                "admin_status": pan.admin_status,
                "admin_note": pan.admin_note,
                "sandbox": pan.verification_mode in ("format_only", "sandbox_api"),
            }
            if pan
            else None
        ),
    }


@router.get("/profile")
def get_founder_profile(
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    profile = _ensure_founder_profile(db, user)
    return {"profile": _serialize_founder_profile(profile)}


@router.patch("/profile")
def update_founder_profile(
    payload: FounderProfileUpdate,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    profile = _ensure_founder_profile(db, user)
    for field in ("business_name", "business_stage", "city", "state", "gender", "category_tag"):
        val = getattr(payload, field)
        if val is not None:
            setattr(profile, field, val.strip() if isinstance(val, str) else val)
    db.commit()
    db.refresh(profile)
    return {"profile": _serialize_founder_profile(profile)}


@router.post("/pan")
def submit_pan(
    payload: PanSubmitRequest,
    request: Request,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    profile = _ensure_founder_profile(db, user)
    result = verify_pan_via_provider(payload.pan, user.full_name, payload.name_on_pan)
    if not result.get("valid"):
        raise AppError(
            code="INVALID_PAN",
            message=result.get("error", "Invalid PAN details."),
            status_code=status.HTTP_400_BAD_REQUEST,
            fields={"pan": result.get("error", "Invalid PAN")},
        )

    encrypted = encrypt_field(result["pan"])
    if profile.pan_record:
        rec = profile.pan_record
        rec.pan_encrypted = encrypted
        rec.pan_masked = result["masked"]
        rec.holder_type = result["holder_type"]
        rec.name_on_pan = payload.name_on_pan.strip()
        rec.name_match_score = result["name_match_score"]
        rec.verification_mode = result["mode"]
        rec.provider_status = result["provider_status"]
        rec.admin_status = "pending"
        rec.admin_note = None
    else:
        rec = PanRecord(
            founder_profile_id=profile.id,
            pan_encrypted=encrypted,
            pan_masked=result["masked"],
            holder_type=result["holder_type"],
            name_on_pan=payload.name_on_pan.strip(),
            name_match_score=result["name_match_score"],
            verification_mode=result["mode"],
            provider_status=result["provider_status"],
            admin_status="pending",
        )
        db.add(rec)

    profile.verification_status = "pending"
    profile.rejection_reason = None
    record_audit(
        db,
        user.id,
        "founder_pan_submitted",
        "founder_profile",
        profile.id,
        {"masked": result["masked"], "mode": result["mode"]},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(profile)
    return {"profile": _serialize_founder_profile(profile), "sandbox": result.get("sandbox", True)}


@router.post("/pan/card")
async def upload_pan_card(
    file: UploadFile = File(...),
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    profile = _ensure_founder_profile(db, user)
    if not profile.pan_record:
        raise AppError(
            code="PAN_REQUIRED_FIRST",
            message="Please submit your PAN number before uploading the PAN card image.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    saved = await save_validated_file(file, subdir="pan_cards", allow_pdf=True)
    profile.pan_record.card_file_path = saved["stored_filename"]
    db.commit()
    db.refresh(profile)
    return {"profile": _serialize_founder_profile(profile)}


@router.post("/gstin")
def submit_gstin(
    payload: GstinSubmitRequest,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    profile = _ensure_founder_profile(db, user)
    pan_plain = decrypt_field(profile.pan_record.pan_encrypted) if profile.pan_record else None
    valid, err = validate_gstin(payload.gstin, pan=pan_plain)
    if not valid:
        raise AppError(
            code="INVALID_GSTIN",
            message=err or "Invalid GSTIN.",
            status_code=status.HTTP_400_BAD_REQUEST,
            fields={"gstin": err or "Invalid GSTIN"},
        )
    profile.gstin = payload.gstin.strip().upper()
    profile.gstin_verified = True
    db.commit()
    db.refresh(profile)
    return {"profile": _serialize_founder_profile(profile)}


@router.get("/gates")
def get_founder_gate_journey(
    idea_id: int | None = None,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    profile = _ensure_founder_profile(db, user)
    now = datetime.now(UTC)
    active_sub = (
        db.query(Subscription)
        .filter(
            Subscription.user_id == user.id,
            Subscription.status.in_(("active", "trial")),
            Subscription.ends_at > now,
        )
        .order_by(Subscription.ends_at.desc())
        .first()
    )

    idea = None
    if idea_id is not None:
        idea = db.query(Idea).filter(Idea.id == idea_id, Idea.founder_id == user.id).first()
    else:
        idea = (
            db.query(Idea)
            .filter(Idea.founder_id == user.id)
            .order_by(Idea.updated_at.desc())
            .first()
        )

    gate1_done = bool(
        user.email_verified and user.phone_verified and profile.verification_status == "approved"
    )
    gate2_done = bool(
        idea
        and idea.state
        in (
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

    snap = None
    fin_plan = None
    fund_check = None
    pitch_pack = None
    docs_approved = False
    if idea:
        snap = (
            db.query(ScoreSnapshot)
            .filter(ScoreSnapshot.idea_id == idea.id)
            .order_by(ScoreSnapshot.computed_at.desc(), ScoreSnapshot.id.desc())
            .first()
        )
        fin_plan = db.query(FinancialPlan).filter(FinancialPlan.idea_id == idea.id).first()
        fund_check = (
            db.query(FundCheck)
            .filter(FundCheck.idea_id == idea.id)
            .order_by(FundCheck.checked_at.desc())
            .first()
        )
        pitch_pack = (
            db.query(PitchPack)
            .filter(PitchPack.idea_id == idea.id)
            .order_by(PitchPack.generated_at.desc())
            .first()
        )
        docs = db.query(Document).filter(Document.idea_id == idea.id).all()
        docs_approved = bool(docs) and all(d.status == "approved" for d in docs)

    gate3_done = bool(snap and snap.verdict == "Go")
    gate4_done = bool(fin_plan is not None)
    gate5_done = bool(fund_check is not None)
    gate6_done = bool(
        gate1_done
        and gate2_done
        and gate3_done
        and gate4_done
        and gate5_done
        and docs_approved
        and pitch_pack
        and pitch_pack.funding_readiness_score >= 75
    )

    return {
        "active_subscription": bool(active_sub),
        "idea_id": idea.id if idea else None,
        "idea_title": idea.title if idea else None,
        "idea_state": idea.state if idea else None,
        "gates": [
            {
                "gate": 1,
                "key": "identity",
                "title": "Identity",
                "status": "completed"
                if gate1_done
                else ("in_progress" if profile.pan_record else "pending"),
                "detail": f"Verification: {profile.verification_status}",
            },
            {
                "gate": 2,
                "key": "idea_approved",
                "title": "Idea approved",
                "status": "completed" if gate2_done else ("in_progress" if idea else "pending"),
                "detail": f"Idea state: {idea.state}" if idea else "Create your first idea",
            },
            {
                "gate": 3,
                "key": "demand_verdict",
                "title": "Demand verdict",
                "status": "completed" if gate3_done else ("in_progress" if snap else "pending"),
                "detail": (
                    f"{snap.verdict} ({float(snap.demand_score):.0f}/100)"
                    if snap
                    else "Awaiting voter responses"
                ),
            },
            {
                "gate": 4,
                "key": "financial_plan",
                "title": "Financial plan",
                "status": "completed" if gate4_done else "pending",
                "detail": (
                    f"Need ₹{int(fin_plan.total_needed_inr):,}"
                    if fin_plan
                    else "Estimate unit costs and break-even"
                ),
            },
            {
                "gate": 5,
                "key": "funds",
                "title": "Funds",
                "status": "completed" if gate5_done else "pending",
                "detail": (
                    f"Gap ₹{int(fund_check.funding_gap_inr):,} ({fund_check.label})"
                    if fund_check
                    else "Check available capital"
                ),
            },
            {
                "gate": 6,
                "key": "funding_readiness",
                "title": "Funding readiness",
                "status": "completed"
                if gate6_done
                else ("in_progress" if pitch_pack else "pending"),
                "detail": (
                    f"Score {pitch_pack.funding_readiness_score}/100"
                    if pitch_pack
                    else "Complete docs & pitch pack"
                ),
            },
        ],
    }
