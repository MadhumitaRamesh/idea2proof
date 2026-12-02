from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import require_super_admin
from app.db.models import Setting, User
from app.db.session import get_db
from app.services.audit import record_audit
from app.services.settings_service import ensure_default_settings, get_setting

router = APIRouter(prefix="/settings", tags=["settings"])


class SettingUpdateRequest(BaseModel):
    value_json: Any
    description: str | None = None


@router.get("/public")
def get_public_settings(db: Session = Depends(get_db)):
    ensure_default_settings(db)
    cfg = get_settings()
    return {
        "env": cfg.env,
        "modes": {
            "email": cfg.email_mode,
            "sms": cfg.sms_mode,
            "pan": cfg.pan_mode,
            "payments": cfg.payment_mode,
            "funds": cfg.funds_mode,
        },
        "feature_flags": get_setting(db, "feature_flags"),
        "voting_windows": get_setting(db, "voting_windows"),
        "reward_rules": get_setting(db, "reward_rules"),
    }


@router.get("")
def list_all_settings(
    _admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    ensure_default_settings(db)
    rows = db.query(Setting).order_by(Setting.key.asc()).all()
    return {
        "items": [
            {
                "key": r.key,
                "value_json": r.value_json,
                "description": r.description,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ]
    }


@router.put("/{key}")
def upsert_setting(
    key: str,
    payload: SettingUpdateRequest,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    row = db.get(Setting, key)
    if row:
        row.value_json = payload.value_json
        if payload.description is not None:
            row.description = payload.description
        row.updated_by_id = admin.id
    else:
        row = Setting(
            key=key,
            value_json=payload.value_json,
            description=payload.description,
            updated_by_id=admin.id,
        )
        db.add(row)
    record_audit(db, admin.id, "setting_updated", "settings", key, {"value": payload.value_json})
    db.commit()
    db.refresh(row)
    return {"key": row.key, "value_json": row.value_json, "description": row.description}
