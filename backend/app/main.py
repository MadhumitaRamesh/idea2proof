import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import (
    AppError,
    app_error_handler,
    error_response,
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.middleware import SecurityHeadersMiddleware
from app.core.rate_limit import limiter
from app.core.security import check_password_strength, hash_password
from app.db.models import User
from app.db.session import SessionLocal

logger = logging.getLogger("idea2proof.startup")
settings = get_settings()


def _bootstrap_first_admin_if_configured() -> None:
    cfg = get_settings()
    if not cfg.bootstrap_admin_email or not cfg.bootstrap_admin_password:
        return
    if cfg.is_production and not cfg.allow_bootstrap_admin_in_prod:
        logger.warning(
            "BOOTSTRAP_ADMIN_EMAIL is set in production but ALLOW_BOOTSTRAP_ADMIN_IN_PROD is false; skipping bootstrap."
        )
        return
    ok, err = check_password_strength(cfg.bootstrap_admin_password)
    if not ok:
        logger.warning("Skipping bootstrap admin: %s", err)
        return
    try:
        db = SessionLocal()
        try:
            any_admin = (
                db.query(User)
                .filter(User.role.in_(("super_admin", "verifier", "moderator")))
                .first()
            )
            if any_admin is not None:
                return
            email = cfg.bootstrap_admin_email.strip().lower()
            existing = db.query(User).filter(User.email == email).first()
            if existing:
                existing.role = "super_admin"
                existing.email_verified = True
                existing.phone_verified = True
            else:
                db.add(
                    User(
                        email=email,
                        phone="+919899000001",
                        full_name=cfg.bootstrap_admin_name,
                        password_hash=hash_password(cfg.bootstrap_admin_password),
                        role="super_admin",
                        email_verified=True,
                        phone_verified=True,
                        is_demo=False,
                    )
                )
            db.commit()
            logger.info("Bootstrapped first super_admin account: %s", email)
        finally:
            db.close()
    except Exception as exc:
        logger.warning("Bootstrap admin check skipped (DB may not be migrated yet): %s", exc)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    cfg = get_settings()
    for warning in cfg.get_startup_warnings():
        logger.warning("[CONFIG WARNING] %s", warning)
    _bootstrap_first_admin_if_configured()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Idea2Proof API",
        version="1.1.0",
        description="Pre-launch demand validation and startup funding guidance platform for Indian founders.",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.state.limiter = limiter

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(SecurityHeadersMiddleware)

    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(_request, _exc):
        return error_response(
            code="RATE_LIMITED",
            message="Too many requests. Please wait a moment and try again.",
            status_code=429,
        )

    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()
