from datetime import UTC, datetime, timedelta

from fastapi import status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import generate_otp_code, hash_otp, verify_otp_hash
from app.db.models import OtpCode, User
from app.integrations.email import build_otp_email_html, send_email
from app.integrations.sms import check_twilio_verify_code, normalize_indian_phone, send_sms_otp

OTP_EXPIRY_MINUTES = 5
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 30
OTP_HOURLY_MAX_SENDS = 5


def mask_contact(channel: str, target: str) -> str:
    clean = target.strip()
    if channel == "email" and "@" in clean:
        local, domain = clean.split("@", 1)
        head = local[:2] if len(local) > 2 else local[:1]
        return f"{head}***@{domain}"
    if len(clean) >= 6:
        return f"{clean[:3]}*****{clean[-3:]}"
    return "******"


def _normalize_target(channel: str, target: str) -> str:
    if channel == "phone":
        norm, err = normalize_indian_phone(target)
        if err or not norm:
            raise AppError(
                code="INVALID_PHONE",
                message=err or "Invalid phone number.",
                status_code=status.HTTP_400_BAD_REQUEST,
                fields={"phone": err or "Invalid phone number"},
            )
        return norm
    return target.strip().lower()


def issue_otp(
    db: Session,
    *,
    user: User | None,
    channel: str,
    target: str,
    purpose: str,
) -> dict:
    now = datetime.now(UTC)
    clean_target = _normalize_target(channel, target)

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
                fields={"cooldown_seconds": wait_s},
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
            message="Maximum 5 OTP sends per hour reached. Please try again later.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    code = generate_otp_code()
    purpose_labels = {
        "verify_email": "Email Verification",
        "verify_phone": "Phone Verification",
        "reset_password": "Password Reset",
        "admin_login": "Admin Sign-In Verification",
    }
    purpose_label = purpose_labels.get(purpose, "Verification Code")

    if channel == "email":
        plain_body = (
            f"Your 6-digit Idea2Proof OTP for {purpose_label} is {code}.\n"
            f"It expires in {OTP_EXPIRY_MINUTES} minutes.\n"
            "If you did not request this, you can safely ignore this email."
        )
        html_body = build_otp_email_html(code, purpose_label, OTP_EXPIRY_MINUTES)
        delivery = send_email(
            to_email=clean_target,
            subject=f"Your Idea2Proof verification code: {code}",
            body=plain_body,
            html_body=html_body,
        )
    else:
        delivery = send_sms_otp(phone=clean_target, code=code, purpose=purpose)

    if not delivery.get("sent"):
        raise AppError(
            code="OTP_DELIVERY_FAILED",
            message=delivery.get("error") or f"Failed to send {channel} OTP.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )

    record = OtpCode(
        user_id=user.id if user else None,
        channel=channel,
        target=clean_target,
        purpose=purpose,
        code_hash=(
            "twilio_verify_managed"
            if delivery.get("provider_checks_code")
            else hash_otp(code, clean_target)
        ),
        expires_at=now + timedelta(minutes=OTP_EXPIRY_MINUTES),
        attempts=0,
        max_attempts=OTP_MAX_ATTEMPTS,
    )
    db.add(record)
    db.commit()

    settings = get_settings()
    resp = {
        "sent": True,
        "channel": channel,
        "purpose": purpose,
        "masked_target": mask_contact(channel, clean_target),
        "expires_in_seconds": OTP_EXPIRY_MINUTES * 60,
        "cooldown_seconds": OTP_RESEND_COOLDOWN_SECONDS,
        "sandbox": bool(delivery.get("sandbox", False)),
        "sandbox_label": delivery.get("sandbox_label"),
        "mode": delivery.get("mode", "console"),
    }
    # Never expose OTP codes in development or production responses.
    # Only return dev_otp when running automated pytest suites (ENV=test) in sandbox mode.
    if settings.env.lower() == "test" and resp["sandbox"]:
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
    clean_target = _normalize_target(channel, target)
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

    if channel == "phone" and record.code_hash == "twilio_verify_managed":
        ok, err_msg = check_twilio_verify_code(clean_target, code.strip())
        if not ok:
            db.commit()
            remaining = max(0, record.max_attempts - record.attempts)
            raise AppError(
                code="OTP_INVALID",
                message=f"{err_msg or 'Incorrect OTP code.'} ({remaining} attempts remaining.)",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
    elif not verify_otp_hash(code.strip(), clean_target, record.code_hash):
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
