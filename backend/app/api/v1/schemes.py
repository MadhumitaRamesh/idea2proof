from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.deps import get_optional_user, require_verified_user
from app.core.errors import AppError
from app.db.models import FounderProfile, SavedScheme, Scheme, User
from app.db.session import get_db
from app.services.schemes import ensure_default_schemes

router = APIRouter(prefix="/schemes", tags=["schemes"])

BANK_LOAN_GUIDE = {
    "title": "Indian Small-Business Bank Loan Guide",
    "disclaimer": "Verify current interest rates, eligibility, and margin requirements directly with your bank or official portal.",
    "steps": [
        {
            "step": 1,
            "title": "Complete Udyam MSME Registration",
            "detail": "Obtain your free Udyam Certificate online before approaching any bank for MSME or MUDRA schemes.",
            "official_url": "https://udyamregistration.gov.in",
        },
        {
            "step": 2,
            "title": "Prepare Your Proof-Backed Project Report (DPR)",
            "detail": "Attach your Idea2Proof Pitch Pack PDF (Demand Score, Price Lab, Break-even, and Risk Simulation) along with supplier quotes.",
            "official_url": None,
        },
        {
            "step": 3,
            "title": "Check Credit-Linked Schemes on JanSamarth",
            "detail": "Use the Government of India JanSamarth portal to compare MUDRA, PMEGP, Stand-Up India, and CGTMSE-backed bank loans in one place.",
            "official_url": "https://www.jansamarth.in",
        },
        {
            "step": 4,
            "title": "Request Collateral-Free Cover (CGTMSE / MUDRA)",
            "detail": "For micro and small units without property collateral, ask your branch manager to process the loan under MUDRA or CGTMSE cover.",
            "official_url": "https://www.cgtmse.in/",
        },
        {
            "step": 5,
            "title": "Submit KYC, Bank Statements & Licences",
            "detail": "Carry your PAN, business address proof, 6–12 months bank statements, GST/FSSAI certificate (if applicable), and machinery quotations.",
            "official_url": "https://www.sidbi.in",
        },
    ],
    "documents_checklist": [
        "Founder PAN Card & Identity/Address Proof (no Aadhaar stored on Idea2Proof)",
        "Udyam MSME Registration Certificate",
        "Detailed Project Report (DPR) + Idea2Proof Pitch Pack PDF",
        "Last 6–12 months Bank Statements",
        "Machinery / Raw Material / Packaging Vendor Quotations",
        "Category Licences (FSSAI / CDSCO / BIS / GST if applicable)",
        "Premise Rent Agreement or Ownership Proof",
    ],
}


def _serialize_scheme(s: Scheme, saved_ids: set[int]) -> dict:
    return {
        "id": s.id,
        "name": s.name,
        "authority": s.authority,
        "level": s.level,
        "state": s.state,
        "sectors": s.sectors_json,
        "gender_focus": s.gender_focus,
        "business_stage": s.business_stage,
        "min_amount_inr": s.min_amount_inr,
        "max_amount_inr": s.max_amount_inr,
        "summary": s.summary,
        "benefits": s.benefits,
        "documents_needed": s.documents_needed_json,
        "official_url": s.official_url,
        "source_url": s.source_url,
        "last_verified_date": s.last_verified_date.isoformat() if s.last_verified_date else None,
        "is_verified": s.is_verified,
        "cta_label": "Apply on the official site",
        "disclaimer": "Verify before applying",
        "is_saved": s.id in saved_ids,
    }


@router.get("")
def list_matching_schemes(
    state: str | None = None,
    sector: str | None = None,
    gender: str | None = None,
    stage: str | None = None,
    gap_inr: int | None = None,
    q: str | None = None,
    page: int = 1,
    page_size: int = 25,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    ensure_default_schemes(db)
    schemes = db.query(Scheme).filter(Scheme.is_active.is_(True)).all()

    # Auto-enrich state/gender from founder profile if user is logged in and didn't override
    if user and not state:
        fp = db.query(FounderProfile).filter(FounderProfile.user_id == user.id).first()
        if fp and fp.state:
            state = fp.state

    matched = []
    for s in schemes:
        if state and s.level == "state" and s.state and s.state.lower() != state.strip().lower():
            continue
        if sector and sector not in (s.sectors_json or []):
            continue
        if gender and s.gender_focus != "all" and s.gender_focus.lower() != gender.strip().lower():
            continue
        if (
            stage
            and s.business_stage != "all"
            and s.business_stage.lower() != stage.strip().lower()
        ):
            continue
        if gap_inr is not None and gap_inr > 0:
            if gap_inr > s.max_amount_inr * 1.5:
                continue
        if q and q.strip():
            term = q.strip().lower()
            if (
                term not in s.name.lower()
                and term not in s.summary.lower()
                and term not in s.authority.lower()
            ):
                continue
        matched.append(s)

    # Sort state matches first, then central
    matched.sort(
        key=lambda s: (0 if (state and s.state and s.state.lower() == state.lower()) else 1, s.id)
    )

    saved_ids: set[int] = set()
    if user:
        saved_ids = {
            r.scheme_id for r in db.query(SavedScheme).filter(SavedScheme.user_id == user.id).all()
        }

    total = len(matched)
    p_size = min(50, max(1, page_size))
    offset = (max(1, page) - 1) * p_size
    page_items = matched[offset : offset + p_size]

    available_states = sorted({s.state for s in schemes if s.state})
    return {
        "items": [_serialize_scheme(s, saved_ids) for s in page_items],
        "available_states": available_states,
        "total": total,
        "page": page,
        "page_size": p_size,
    }


@router.post("/{scheme_id}/save")
def save_scheme(
    scheme_id: int,
    idea_id: int | None = None,
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
):
    scheme = db.get(Scheme, scheme_id)
    if not scheme:
        raise AppError(
            code="SCHEME_NOT_FOUND",
            message="Scheme not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    existing = (
        db.query(SavedScheme)
        .filter(SavedScheme.user_id == user.id, SavedScheme.scheme_id == scheme_id)
        .first()
    )
    if existing:
        db.delete(existing)
        db.commit()
        return {"saved": False}
    db.add(SavedScheme(user_id=user.id, scheme_id=scheme_id, idea_id=idea_id))
    db.commit()
    return {"saved": True}


@router.get("/saved/mine")
def my_saved_schemes(
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Scheme)
        .join(SavedScheme, SavedScheme.scheme_id == Scheme.id)
        .filter(SavedScheme.user_id == user.id)
        .all()
    )
    saved_ids = {s.id for s in rows}
    return {"items": [_serialize_scheme(s, saved_ids) for s in rows], "total": len(rows)}


@router.get("/loan-guide")
def get_bank_loan_guide():
    return BANK_LOAN_GUIDE
