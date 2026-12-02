from collections.abc import Callable

import jwt
from fastapi import Depends, Header, Request, status
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import decode_access_token
from app.db.models import User
from app.db.session import get_db

ADMIN_ROLES = ("super_admin", "verifier", "moderator")


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError(
            code="UNAUTHORIZED",
            message="Authentication required.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    token = authorization.split(" ", 1)[1].strip()
    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise AppError(
            code="INVALID_TOKEN",
            message="Your session has expired or is invalid. Please sign in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise AppError(
            code="ACCOUNT_INACTIVE",
            message="Account not found or deactivated.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    if user.is_frozen:
        raise AppError(
            code="ACCOUNT_FROZEN",
            message="Your account has been frozen by an administrator. Contact support for help.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return user


def get_optional_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User | None:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    try:
        return get_current_user(authorization=authorization, db=db)
    except AppError:
        return None


def require_verified_user(user: User = Depends(get_current_user)) -> User:
    if not (user.email_verified and user.phone_verified):
        raise AppError(
            code="VERIFICATION_REQUIRED",
            message="Please verify both your email and phone number before continuing.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return user


def require_roles(*allowed_roles: str) -> Callable:
    def dependency(user: User = Depends(require_verified_user)) -> User:
        if user.role not in allowed_roles:
            raise AppError(
                code="FORBIDDEN",
                message="You do not have permission to access this resource.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return user

    return dependency


require_founder = require_roles("founder")
require_voter_or_founder = require_roles("voter", "founder")
require_partner = require_roles("partner")
require_any_admin = require_roles("super_admin", "verifier", "moderator")
require_super_admin = require_roles("super_admin")
require_verifier = require_roles("super_admin", "verifier")
require_moderator = require_roles("super_admin", "moderator")


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
