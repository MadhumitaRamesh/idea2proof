from fastapi import APIRouter

from app.api.v1 import (
    auth,
    founders,
    health,
    ideas,
    media,
    moderation,
    notifications,
    otp,
    payments,
    plans,
    settings,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(otp.router)
api_router.include_router(users.router)
api_router.include_router(founders.router)
api_router.include_router(plans.router)
api_router.include_router(payments.router)
api_router.include_router(ideas.router)
api_router.include_router(media.router)
api_router.include_router(moderation.router)
api_router.include_router(notifications.router)
api_router.include_router(settings.router)
