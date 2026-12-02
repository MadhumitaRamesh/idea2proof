from typing import Any

from fastapi import HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        fields: dict[str, Any] | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        self.fields = fields or {}
        super().__init__(message)


def error_response(
    code: str,
    message: str,
    status_code: int = status.HTTP_400_BAD_REQUEST,
    fields: dict[str, Any] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message, "fields": fields or {}}},
    )


async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    return error_response(
        code=exc.code,
        message=exc.message,
        status_code=exc.status_code,
        fields=exc.fields,
    )


async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail
    if isinstance(detail, dict) and "code" in detail:
        return error_response(
            code=str(detail.get("code", "HTTP_ERROR")),
            message=str(detail.get("message", "Request failed")),
            status_code=exc.status_code,
            fields=detail.get("fields", {}),
        )
    return error_response(
        code=f"HTTP_{exc.status_code}",
        message=str(detail) if detail else "Request failed",
        status_code=exc.status_code,
    )


async def validation_exception_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    fields: dict[str, str] = {}
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", []) if part != "body")
        fields[loc or "body"] = err.get("msg", "Invalid value")
    return error_response(
        code="VALIDATION_ERROR",
        message="Please check the highlighted fields and try again.",
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        fields=fields,
    )


async def unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response(
        code="INTERNAL_ERROR",
        message="Something went wrong on our side. Please try again shortly.",
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
