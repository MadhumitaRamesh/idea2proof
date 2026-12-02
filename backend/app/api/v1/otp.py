from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.deps import get_optional_user
from app.core.errors import AppError
from app.core.rate_limit import limiter
from app.db.models import User
from app.db.session import get_db
from app.schemas.auth import OtpSendRequest, OtpVerifyRequest, UserOut
from app.services.otp_service import issue_otp, verify_otp

router = APIRouter(prefix="/otp", tags=["otp"])


@router.post("/send")
@limiter.limit("10/minute")
def send_otp(
    payload: OtpSendRequest,
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    target = payload.target.strip().lower()
    if user is None:
        if payload.channel == "email":
            user = db.query(User).filter(User.email == target).first()
        else:
            user = db.query(User).filter(User.phone == payload.target.strip()).first()
    if not user and payload.purpose in ("verify_email", "verify_phone"):
        raise AppError(
            code="USER_NOT_FOUND",
            message="No account found for this email or phone.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return issue_otp(
        db,
        user=user,
        channel=payload.channel,
        target=payload.target.strip(),
        purpose=payload.purpose,
    )


@router.post("/verify")
@limiter.limit("20/minute")
def verify_otp_route(
    payload: OtpVerifyRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    record = verify_otp(
        db,
        channel=payload.channel,
        target=payload.target.strip(),
        purpose=payload.purpose,
        code=payload.code,
    )
    user = db.get(User, record.user_id) if record.user_id else None
    if user is None:
        if payload.channel == "email":
            user = db.query(User).filter(User.email == payload.target.strip().lower()).first()
        else:
            user = db.query(User).filter(User.phone == payload.target.strip()).first()

    if user is not None:
        if payload.purpose == "verify_email":
            user.email_verified = True
        elif payload.purpose == "verify_phone":
            user.phone_verified = True
        db.commit()
        db.refresh(user)

    return {
        "verified": True,
        "channel": payload.channel,
        "purpose": payload.purpose,
        "user": UserOut.from_user(user).model_dump() if user else None,
    }
