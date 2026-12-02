from datetime import UTC, datetime, timedelta

from fastapi import status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import generate_otp_code, hash_otp, verify_otp_hash
from app.db.models import OtpCode, User
from app.integrations.email import send_email
from app.integrations.sms import send_sms_otp

OTP_EXPIRY_MINUTES = 5
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 30
OTP_HOURLY_MAX_SENDS = 5


def issue_otp(
    db: Session,
    *,
    user: User | None,
    channel: str,
    target: str,
    purpose: str,
) -> dict:
    now = datetime.now(UTC)
    clean_target = target.strip().lower()

    # Check 30s resend cooldown
    latest = (
        db.query(OtpCode)
        .filter(
            OtpCode.channel == channel,
            OtpCode.target == clean_target,
            OtpCode.purpose == purpose,
        )
        .order_by(OtpCode.created_at.desc())
        .first()
    )
    if latest is not None:
        latest_created = (
            latest.created_at
            if latest.created_at.tzinfo is not None
            else latest.created_at.replace(tzinfo=UTC)
        )
        elapsed = (now - latest_created).total_seconds()
        if elapsed < OTP_RESEND_COOLDOWN_SECONDS:
            wait_s = int(OTP_RESEND_COOLDOWN_SECONDS - elapsed) + 1
            raise AppError(
                code="OTP_COOLDOWN",
                message=f"Please wait {wait_s} seconds before requesting another OTP.",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            )

    # Check hourly send limit (max 5 sends per hour per email or phone)
    one_hour_ago = now - timedelta(hours=1)
    recent_count = (
        db.query(func.count(OtpCode.id))
        .filter(
            OtpCode.channel == channel,
            OtpCode.target == clean_target,
            OtpCode.created_at >= one_hour_ago,
        )
        .scalar()
        or 0
    )
    if recent_count >= OTP_HOURLY_MAX_SENDS:
        raise AppError(
            code="OTP_HOURLY_LIMIT",
            message="Maximum OTP sends reached for this hour. Please try again later.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    code = generate_otp_code()
    record = OtpCode(
        user_id=user.id if user else None,
        channel=channel,
        target=clean_target,
        purpose=purpose,
        code_hash=hash_otp(code, clean_target),
        expires_at=now + timedelta(minutes=OTP_EXPIRY_MINUTES),
        attempts=0,
        max_attempts=OTP_MAX_ATTEMPTS,
    )
    db.add(record)
    db.commit()

    if channel == "email":
        delivery = send_email(
            to_email=clean_target,
            subject=f"Your Idea2Proof verification code: {code}",
            body=(
                f"Your 6-digit Idea2Proof OTP is {code}.\n"
                f"It expires in {OTP_EXPIRY_MINUTES} minutes.\n"
                "If you did not request this, you can safely ignore this email."
            ),
        )
    else:
        delivery = send_sms_otp(phone=clean_target, code=code, purpose=purpose)

    settings = get_settings()
    resp = {
        "sent": True,
        "channel": channel,
        "purpose": purpose,
        "expires_in_seconds": OTP_EXPIRY_MINUTES * 60,
        "sandbox": delivery.get("sandbox", True),
        "mode": delivery.get("mode", "console"),
    }
    # In non-production dev/test modes, expose dev_otp so local users & automated tests can verify cleanly
    if not settings.is_production:
        resp["dev_otp"] = code
    return resp


def verify_otp(
    db: Session,
    *,
    channel: str,
    target: str,
    purpose: str,
    code: str,
) -> OtpCode:
    now = datetime.now(UTC)
    clean_target = target.strip().lower()
    record = (
        db.query(OtpCode)
        .filter(
            OtpCode.channel == channel,
            OtpCode.target == clean_target,
            OtpCode.purpose == purpose,
            OtpCode.consumed_at.is_(None),
        )
        .order_by(OtpCode.created_at.desc())
        .first()
    )
    if not record:
        raise AppError(
            code="OTP_NOT_FOUND",
            message="No active OTP found. Please request a new code.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    expires_at = (
        record.expires_at
        if record.expires_at.tzinfo is not None
        else record.expires_at.replace(tzinfo=UTC)
    )
    if now > expires_at:
        raise AppError(
            code="OTP_EXPIRED",
            message="This OTP has expired. Please request a new code.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if record.attempts >= record.max_attempts:
        raise AppError(
            code="OTP_MAX_ATTEMPTS",
            message="Too many incorrect attempts. Please request a new code.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    record.attempts += 1
    if not verify_otp_hash(code.strip(), clean_target, record.code_hash):
        db.commit()
        remaining = max(0, record.max_attempts - record.attempts)
        raise AppError(
            code="OTP_INVALID",
            message=f"Incorrect OTP code. {remaining} attempts remaining.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    record.consumed_at = now
    db.commit()
    return record
