from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class SignupRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(min_length=10, max_length=20)
    password: str = Field(min_length=10, max_length=128)
    role: Literal["founder", "voter", "partner"] = "founder"
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    gender: str | None = Field(default=None, max_length=30)
    # Partner optional fields at signup
    org_name: str | None = Field(default=None, max_length=200)
    partner_type: Literal["vc", "incubator"] | None = None
    website: str | None = Field(default=None, max_length=255)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class OtpSendRequest(BaseModel):
    channel: Literal["email", "phone"]
    target: str = Field(min_length=5, max_length=255)
    purpose: Literal["verify_email", "verify_phone", "reset_password"]


class OtpVerifyRequest(BaseModel):
    channel: Literal["email", "phone"]
    target: str = Field(min_length=5, max_length=255)
    purpose: Literal["verify_email", "verify_phone", "reset_password"]
    code: str = Field(min_length=6, max_length=6)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp_code: str = Field(min_length=6, max_length=6)
    new_password: str = Field(min_length=10, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class UserProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    gender: str | None = Field(default=None, max_length=30)
    bio: str | None = Field(default=None, max_length=500)


class NotificationPrefsUpdate(BaseModel):
    notification_daily_cap: int = Field(ge=1, le=100)
    email_notifications: bool
    in_app_notifications: bool


class PrivacyPrefsUpdate(BaseModel):
    privacy_public_profile: bool


class FounderProfileUpdate(BaseModel):
    business_name: str | None = Field(default=None, max_length=200)
    business_stage: Literal["idea", "prototype", "early_revenue", "scaling"] | None = None
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    gender: str | None = Field(default=None, max_length=30)
    category_tag: str | None = Field(default=None, max_length=40)


class PanSubmitRequest(BaseModel):
    pan: str = Field(min_length=10, max_length=10)
    name_on_pan: str = Field(min_length=2, max_length=150)


class GstinSubmitRequest(BaseModel):
    gstin: str = Field(min_length=15, max_length=15)


class UserOut(BaseModel):
    id: int
    email: str
    phone: str
    full_name: str
    role: str
    email_verified: bool
    phone_verified: bool
    is_verified: bool
    is_frozen: bool
    city: str | None
    state: str | None
    gender: str | None
    bio: str | None
    notification_daily_cap: int
    email_notifications: bool
    in_app_notifications: bool
    privacy_public_profile: bool
    is_demo: bool
    created_at: datetime

    @classmethod
    def from_user(cls, user) -> "UserOut":
        return cls(
            id=user.id,
            email=user.email,
            phone=user.phone,
            full_name=user.full_name,
            role=user.role,
            email_verified=user.email_verified,
            phone_verified=user.phone_verified,
            is_verified=bool(user.email_verified and user.phone_verified),
            is_frozen=user.is_frozen,
            city=user.city,
            state=user.state,
            gender=user.gender,
            bio=user.bio,
            notification_daily_cap=user.notification_daily_cap,
            email_notifications=user.email_notifications,
            in_app_notifications=user.in_app_notifications,
            privacy_public_profile=user.privacy_public_profile,
            is_demo=user.is_demo,
            created_at=user.created_at,
        )
