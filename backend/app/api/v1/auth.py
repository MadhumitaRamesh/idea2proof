from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import ADMIN_ROLES, get_client_ip, get_current_user
from app.core.errors import AppError
from app.core.rate_limit import limiter
from app.core.security import (
    check_password_strength,
    create_access_token,
    create_admin_challenge_token,
    decode_admin_challenge_token,
    generate_refresh_token,
    hash_password,
    sha256_hex,
    verify_password,
)
from app.db.models import Device, FounderProfile, FraudFlag, Partner, RefreshToken, User
from app.db.session import get_db
from app.integrations.sms import normalize_indian_phone
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    ResetPasswordRequest,
    SignupRequest,
    UserOut,
)
from app.services.audit import record_audit
from app.services.otp_service import issue_otp, verify_otp

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE_NAME = "i2p_refresh_token"


def _set_refresh_cookie(response: Response, raw_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.refresh_token_expire_days * 86400,
        path="/api/v1/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path="/api/v1/auth")


def _record_device_and_check_multi_account(db: Session, user: User, request: Request) -> None:
    device_fp = request.headers.get("x-device-id")
    if not device_fp:
        return
    ua_hash = sha256_hex(request.headers.get("user-agent", ""))
    ip_hash = sha256_hex(get_client_ip(request))
    existing = (
        db.query(Device)
        .filter(Device.device_fingerprint == device_fp, Device.user_id == user.id)
        .first()
    )
    now = datetime.now(UTC)
    if existing:
        existing.last_seen_at = now
        existing.user_agent_hash = ua_hash
        existing.ip_hash = ip_hash
    else:
        db.add(
            Device(
                device_fingerprint=device_fp,
                user_agent_hash=ua_hash,
                ip_hash=ip_hash,
                user_id=user.id,
            )
        )
        other_users = (
            db.query(Device)
            .filter(Device.device_fingerprint == device_fp, Device.user_id != user.id)
            .count()
        )
        if other_users >= 1:
            already_flagged = (
                db.query(FraudFlag)
                .filter(
                    FraudFlag.user_id == user.id,
                    FraudFlag.device_fingerprint == device_fp,
                    FraudFlag.reason_code == "multi_account_device",
                    FraudFlag.status == "open",
                )
                .first()
            )
            if not already_flagged:
                db.add(
                    FraudFlag(
                        user_id=user.id,
                        device_fingerprint=device_fp,
                        reason_code="multi_account_device",
                        details="Multiple accounts detected on the same browser device.",
                        status="open",
                    )
                )


def _issue_session_tokens(db: Session, user: User, request: Request, response: Response) -> dict:
    settings = get_settings()
    access_token = create_access_token(user.id, user.role)
    raw_refresh = generate_refresh_token()
    rt = RefreshToken(
        user_id=user.id,
        token_hash=sha256_hex(raw_refresh),
        device_id=request.headers.get("x-device-id"),
        user_agent_hash=sha256_hex(request.headers.get("user-agent", "")),
        expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(rt)
    db.commit()
    _set_refresh_cookie(response, raw_refresh)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.access_token_expire_minutes * 60,
        "user": UserOut.from_user(user).model_dump(),
    }


@router.post("/signup", status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
def signup(
    payload: SignupRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    ok, err_msg = check_password_strength(payload.password)
    if not ok:
        raise AppError(
            code="WEAK_PASSWORD",
            message=err_msg or "Password is too weak.",
            status_code=status.HTTP_400_BAD_REQUEST,
            fields={"password": err_msg},
        )

    email = payload.email.strip().lower()
    phone, phone_err = normalize_indian_phone(payload.phone)
    if phone_err or not phone:
        raise AppError(
            code="INVALID_PHONE",
            message=phone_err or "Invalid phone number.",
            status_code=status.HTTP_400_BAD_REQUEST,
            fields={"phone": phone_err or "Invalid phone number"},
        )

    if db.query(User).filter(User.email == email).first():
        raise AppError(
            code="EMAIL_EXISTS",
            message="An account with this email already exists.",
            status_code=status.HTTP_409_CONFLICT,
            fields={"email": "Email already registered"},
        )
    if db.query(User).filter(User.phone == phone).first():
        raise AppError(
            code="PHONE_EXISTS",
            message="An account with this phone number already exists.",
            status_code=status.HTTP_409_CONFLICT,
            fields={"phone": "Phone number already registered"},
        )

    if payload.role == "partner" and not payload.org_name:
        raise AppError(
            code="PARTNER_ORG_REQUIRED",
            message="Organisation name is required for partner accounts.",
            status_code=status.HTTP_400_BAD_REQUEST,
            fields={"org_name": "Organisation name is required"},
        )

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        phone=phone,
        password_hash=hash_password(payload.password),
        role=payload.role,
        city=payload.city,
        state=payload.state,
        gender=payload.gender,
    )
    db.add(user)
    db.flush()

    if payload.role == "founder":
        db.add(
            FounderProfile(
                user_id=user.id,
                city=payload.city,
                state=payload.state,
                gender=payload.gender,
            )
        )
    elif payload.role == "partner":
        db.add(
            Partner(
                user_id=user.id,
                org_name=(payload.org_name or "").strip(),
                partner_type=payload.partner_type or "vc",
                website=payload.website,
                approval_status="pending",
            )
        )

    _record_device_and_check_multi_account(db, user, request)
    record_audit(
        db,
        user.id,
        "user_signup",
        "user",
        user.id,
        {"role": user.role},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)

    email_otp = issue_otp(db, user=user, channel="email", target=email, purpose="verify_email")
    phone_otp = issue_otp(db, user=user, channel="phone", target=phone, purpose="verify_phone")

    session = _issue_session_tokens(db, user, request, response)
    session["otp"] = {
        "email": email_otp,
        "phone": phone_otp,
    }
    return session


@router.post("/login")
@limiter.limit("15/minute")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise AppError(
            code="INVALID_CREDENTIALS",
            message="Incorrect email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    if not user.is_active:
        raise AppError(
            code="ACCOUNT_INACTIVE",
            message="This account is inactive.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if user.is_frozen:
        raise AppError(
            code="ACCOUNT_FROZEN",
            message="This account has been frozen by an administrator.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    _record_device_and_check_multi_account(db, user, request)
    record_audit(db, user.id, "user_login", "user", user.id, {}, ip_address=get_client_ip(request))
    db.commit()
    return _issue_session_tokens(db, user, request, response)


@router.post("/refresh")
def refresh_token(
    request: Request,
    response: Response,
    i2p_refresh_token: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    if not i2p_refresh_token:
        raise AppError(
            code="MISSING_REFRESH_TOKEN",
            message="Refresh token missing. Please sign in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    token_hash = sha256_hex(i2p_refresh_token)
    rt = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
    now = datetime.now(UTC)
    if not rt or rt.revoked_at is not None:
        _clear_refresh_cookie(response)
        raise AppError(
            code="INVALID_REFRESH_TOKEN",
            message="Session expired or revoked. Please sign in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    exp = rt.expires_at if rt.expires_at.tzinfo else rt.expires_at.replace(tzinfo=UTC)
    if now > exp:
        rt.revoked_at = now
        db.commit()
        _clear_refresh_cookie(response)
        raise AppError(
            code="REFRESH_TOKEN_EXPIRED",
            message="Session expired. Please sign in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    user = db.get(User, rt.user_id)
    if not user or not user.is_active or user.is_frozen:
        rt.revoked_at = now
        db.commit()
        _clear_refresh_cookie(response)
        raise AppError(
            code="ACCOUNT_UNAVAILABLE",
            message="Account is unavailable.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    # Rotate refresh token
    settings = get_settings()
    new_raw = generate_refresh_token()
    new_rt = RefreshToken(
        user_id=user.id,
        token_hash=sha256_hex(new_raw),
        device_id=request.headers.get("x-device-id"),
        user_agent_hash=sha256_hex(request.headers.get("user-agent", "")),
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(new_rt)
    db.flush()
    rt.revoked_at = now
    rt.replaced_by_id = new_rt.id
    db.commit()

    _set_refresh_cookie(response, new_raw)
    return {
        "access_token": create_access_token(user.id, user.role),
        "token_type": "bearer",
        "expires_in": settings.access_token_expire_minutes * 60,
        "user": UserOut.from_user(user).model_dump(),
    }


@router.post("/logout")
def logout(
    response: Response,
    i2p_refresh_token: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    if i2p_refresh_token:
        token_hash = sha256_hex(i2p_refresh_token)
        rt = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
        if rt and rt.revoked_at is None:
            rt.revoked_at = datetime.now(UTC)
            db.commit()
    _clear_refresh_cookie(response)
    return {"logged_out": True}


@router.post("/forgot-password")
@limiter.limit("5/minute")
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user:
        return {"sent": True, "message": "If an account exists for this email, an OTP was sent."}
    otp_info = issue_otp(db, user=user, channel="email", target=email, purpose="reset_password")
    return {
        "sent": True,
        "message": "If an account exists for this email, an OTP was sent.",
        **({k: v for k, v in otp_info.items() if k in ("dev_otp", "sandbox", "mode")}),
    }


@router.post("/reset-password")
@limiter.limit("10/minute")
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    ok, err_msg = check_password_strength(payload.new_password)
    if not ok:
        raise AppError(
            code="WEAK_PASSWORD",
            message=err_msg or "Password is too weak.",
            status_code=status.HTTP_400_BAD_REQUEST,
            fields={"new_password": err_msg},
        )
    email = payload.email.strip().lower()
    verify_otp(
        db,
        channel="email",
        target=email,
        purpose="reset_password",
        code=payload.otp_code,
    )
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise AppError(
            code="USER_NOT_FOUND",
            message="Account not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    user.password_hash = hash_password(payload.new_password)
    # Revoke all existing refresh tokens
    now = datetime.now(UTC)
    db.query(RefreshToken).filter(
        RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)
    ).update({"revoked_at": now})
    record_audit(
        db, user.id, "password_reset", "user", user.id, {}, ip_address=get_client_ip(request)
    )
    db.commit()
    return {"reset": True}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, user.password_hash):
        raise AppError(
            code="INVALID_PASSWORD",
            message="Current password is incorrect.",
            status_code=status.HTTP_400_BAD_REQUEST,
            fields={"current_password": "Incorrect current password"},
        )
    ok, err_msg = check_password_strength(payload.new_password)
    if not ok:
        raise AppError(
            code="WEAK_PASSWORD",
            message=err_msg or "Password is too weak.",
            status_code=status.HTTP_400_BAD_REQUEST,
            fields={"new_password": err_msg},
        )
    user.password_hash = hash_password(payload.new_password)
    record_audit(
        db, user.id, "password_changed", "user", user.id, {}, ip_address=get_client_ip(request)
    )
    db.commit()
    return {"changed": True}


class AdminVerifyOtpRequest(BaseModel):
    challenge_token: str = Field(min_length=10)
    otp_code: str = Field(min_length=6, max_length=6)


class AdminResendOtpRequest(BaseModel):
    challenge_token: str = Field(min_length=10)


@router.post("/admin/login")
@limiter.limit("10/minute")
def admin_login_step1(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise AppError(
            code="INVALID_CREDENTIALS",
            message="Incorrect admin email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    if user.role not in ADMIN_ROLES:
        raise AppError(
            code="ADMIN_ONLY",
            message="This sign-in portal is restricted to administrators. Use the standard sign-in page instead.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if not user.is_active or user.is_frozen:
        raise AppError(
            code="ACCOUNT_UNAVAILABLE",
            message="This administrator account is inactive or frozen.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    otp_info = issue_otp(db, user=user, channel="email", target=user.email, purpose="admin_login")
    challenge = create_admin_challenge_token(user.id, user.email)
    record_audit(
        db,
        user.id,
        "admin_login_otp_sent",
        "user",
        user.id,
        {"role": user.role},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {
        "otp_required": True,
        "challenge_token": challenge,
        "role": user.role,
        "otp": otp_info,
    }


@router.post("/admin/resend-otp")
@limiter.limit("5/minute")
def admin_resend_otp(
    payload: AdminResendOtpRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    import jwt

    try:
        claims = decode_admin_challenge_token(payload.challenge_token)
        user_id = int(claims["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise AppError(
            code="CHALLENGE_EXPIRED",
            message="Admin verification session expired. Please enter your email and password again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    user = db.get(User, user_id)
    if not user or user.role not in ADMIN_ROLES:
        raise AppError(
            code="ADMIN_ONLY",
            message="Administrator account not found.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    otp_info = issue_otp(db, user=user, channel="email", target=user.email, purpose="admin_login")
    return {"otp": otp_info}


@router.post("/admin/verify-otp")
@limiter.limit("15/minute")
def admin_login_step2_verify(
    payload: AdminVerifyOtpRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    import jwt

    try:
        claims = decode_admin_challenge_token(payload.challenge_token)
        user_id = int(claims["sub"])
        email = str(claims["email"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise AppError(
            code="CHALLENGE_EXPIRED",
            message="Admin verification session expired. Please sign in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    user = db.get(User, user_id)
    if not user or user.role not in ADMIN_ROLES or not user.is_active or user.is_frozen:
        raise AppError(
            code="ADMIN_ONLY",
            message="Administrator account unavailable.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    verify_otp(
        db,
        channel="email",
        target=email,
        purpose="admin_login",
        code=payload.otp_code,
    )
    # Admins skip PAN and plan checks; ensure email/phone verified flags don't block admin routes
    if not user.email_verified or not user.phone_verified:
        user.email_verified = True
        user.phone_verified = True

    record_audit(
        db,
        user.id,
        "admin_login_verified",
        "user",
        user.id,
        {"role": user.role},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return _issue_session_tokens(db, user, request, response)
