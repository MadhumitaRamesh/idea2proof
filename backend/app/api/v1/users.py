from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.models import User
from app.db.session import get_db
from app.schemas.auth import (
    NotificationPrefsUpdate,
    PrivacyPrefsUpdate,
    UserOut,
    UserProfileUpdate,
)

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me")
def get_me(user: User = Depends(get_current_user)):
    return {"user": UserOut.from_user(user).model_dump()}


@router.patch("/me/profile")
def update_my_profile(
    payload: UserProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    for field in ("full_name", "city", "state", "gender", "bio"):
        val = getattr(payload, field)
        if val is not None:
            setattr(user, field, val.strip() if isinstance(val, str) else val)
    db.commit()
    db.refresh(user)
    return {"user": UserOut.from_user(user).model_dump()}


@router.patch("/me/notifications-settings")
def update_notification_settings(
    payload: NotificationPrefsUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user.notification_daily_cap = payload.notification_daily_cap
    user.email_notifications = payload.email_notifications
    user.in_app_notifications = payload.in_app_notifications
    db.commit()
    db.refresh(user)
    return {"user": UserOut.from_user(user).model_dump()}


@router.patch("/me/privacy")
def update_privacy_settings(
    payload: PrivacyPrefsUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user.privacy_public_profile = payload.privacy_public_profile
    db.commit()
    db.refresh(user)
    return {"user": UserOut.from_user(user).model_dump()}
