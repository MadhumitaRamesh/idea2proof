from fastapi import APIRouter

from app.api.v1 import (
    auth,
    explore,
    founders,
    health,
    ideas,
    media,
    moderation,
    notifications,
    otp,
    payments,
    plans,
    pledges,
    responses,
    rewards,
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
api_router.include_router(explore.router)
api_router.include_router(responses.router)
api_router.include_router(pledges.router)
api_router.include_router(rewards.router)
api_router.include_router(notifications.router)
api_router.include_router(settings.router)
