from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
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

settings = get_settings()
limiter = Limiter(key_func=get_remote_address, enabled=settings.rate_limit_enabled)


def create_app() -> FastAPI:
    app = FastAPI(
        title="Idea2Proof API",
        version="1.0.0",
        description="Pre-launch demand validation and startup funding guidance platform for Indian founders.",
        docs_url="/docs",
        redoc_url="/redoc",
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
