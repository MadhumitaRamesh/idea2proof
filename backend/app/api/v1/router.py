from fastapi import APIRouter

from app.api.v1 import auth, founders, health, otp, settings, users

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(otp.router)
api_router.include_router(users.router)
api_router.include_router(founders.router)
api_router.include_router(settings.router)
