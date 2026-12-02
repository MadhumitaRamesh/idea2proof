from fastapi import APIRouter

from app.api.v1 import (
    admin,
    auth,
    compliance,
    documents,
    explore,
    financials,
    founders,
    funds,
    health,
    ideas,
    introductions,
    media,
    moderation,
    notifications,
    otp,
    partners,
    payments,
    pitch,
    plans,
    pledges,
    responses,
    results,
    rewards,
    schemes,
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
api_router.include_router(results.router)
api_router.include_router(financials.router)
api_router.include_router(compliance.router)
api_router.include_router(documents.router)
api_router.include_router(funds.router)
api_router.include_router(schemes.router)
api_router.include_router(pitch.router)
api_router.include_router(partners.router)
api_router.include_router(introductions.router)
api_router.include_router(notifications.router)
api_router.include_router(admin.router)
api_router.include_router(settings.router)
