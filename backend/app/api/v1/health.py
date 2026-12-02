from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
def health_check(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    db_ok = False
    pg_trgm_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
        ext = db.execute(
            text("SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm'")
        ).scalar_one_or_none()
        pg_trgm_ok = ext is not None
    except Exception:
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.app_name,
        "env": settings.env,
        "database": "connected" if db_ok else "unavailable",
        "pg_trgm": pg_trgm_ok,
        "modes": {
            "email": settings.email_mode,
            "sms": settings.sms_mode,
            "pan": settings.pan_mode,
            "payments": settings.payment_mode,
            "funds": settings.funds_mode,
        },
    }
