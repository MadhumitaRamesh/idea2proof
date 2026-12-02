from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

IDEA_STATES = (
    "draft",
    "submitted",
    "changes_requested",
    "rejected",
    "live",
    "closed",
    "verdict_ready",
    "compliance",
    "documents_review",
    "funds_check",
    "funding",
    "launched",
    "archived",
)

USER_ROLES = (
    "voter",
    "founder",
    "partner",
    "super_admin",
    "verifier",
    "moderator",
)

PLEDGE_STATES = (
    "pledged",
    "charge_pending",
    "charged_test",
    "cancelled",
    "released",
)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('voter','founder','partner','super_admin','verifier','moderator')",
            name="ck_users_role",
        ),
        CheckConstraint(
            "notification_daily_cap >= 1 AND notification_daily_cap <= 100",
            name="ck_users_notif_cap",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    phone_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_frozen: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    city: Mapped[str | None] = mapped_column(String(100))
    state: Mapped[str | None] = mapped_column(String(100))
    gender: Mapped[str | None] = mapped_column(String(30))
    bio: Mapped[str | None] = mapped_column(Text)
    notification_daily_cap: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    email_notifications: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    in_app_notifications: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    privacy_public_profile: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    founder_profile: Mapped["FounderProfile | None"] = relationship(
        back_populates="user", uselist=False, foreign_keys="FounderProfile.user_id"
    )
    partner_profile: Mapped["Partner | None"] = relationship(
        back_populates="user", uselist=False, foreign_keys="Partner.user_id"
    )


class OtpCode(Base):
    __tablename__ = "otp_codes"
    __table_args__ = (
        CheckConstraint("channel IN ('email','phone')", name="ck_otp_channel"),
        CheckConstraint(
            "purpose IN ('verify_email','verify_phone','reset_password','admin_login')",
            name="ck_otp_purpose",
        ),
        Index("ix_otp_target_created", "target", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    channel: Mapped[str] = mapped_column(String(16), nullable=False)
    target: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False)
    code_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    device_id: Mapped[str | None] = mapped_column(String(128))
    user_agent_hash: Mapped[str | None] = mapped_column(String(128))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replaced_by_id: Mapped[int | None] = mapped_column(ForeignKey("refresh_tokens.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Device(Base):
    __tablename__ = "devices"
    __table_args__ = (
        UniqueConstraint("device_fingerprint", "user_id", name="uq_devices_fp_user"),
        Index("ix_devices_fp", "device_fingerprint"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_fingerprint: Mapped[str] = mapped_column(String(128), nullable=False)
    user_agent_hash: Mapped[str | None] = mapped_column(String(128))
    ip_hash: Mapped[str | None] = mapped_column(String(128))
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class FounderProfile(TimestampMixin, Base):
    __tablename__ = "founder_profiles"
    __table_args__ = (
        CheckConstraint(
            "verification_status IN ('unsubmitted','pending','approved','rejected')",
            name="ck_founder_verification_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    business_name: Mapped[str | None] = mapped_column(String(200))
    business_stage: Mapped[str] = mapped_column(String(40), default="idea", nullable=False)
    city: Mapped[str | None] = mapped_column(String(100))
    state: Mapped[str | None] = mapped_column(String(100))
    gender: Mapped[str | None] = mapped_column(String(30))
    category_tag: Mapped[str | None] = mapped_column(String(40))
    gstin: Mapped[str | None] = mapped_column(String(20))
    gstin_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(30), default="unsubmitted", nullable=False
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    verified_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped["User"] = relationship(back_populates="founder_profile", foreign_keys=[user_id])
    pan_record: Mapped["PanRecord | None"] = relationship(
        back_populates="founder_profile", uselist=False
    )


class PanRecord(TimestampMixin, Base):
    __tablename__ = "pan_records"
    __table_args__ = (
        CheckConstraint(
            "admin_status IN ('pending','approved','rejected')", name="ck_pan_admin_status"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    founder_profile_id: Mapped[int] = mapped_column(
        ForeignKey("founder_profiles.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    pan_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    pan_masked: Mapped[str] = mapped_column(String(20), nullable=False)
    holder_type: Mapped[str] = mapped_column(String(10), nullable=False)
    name_on_pan: Mapped[str] = mapped_column(String(150), nullable=False)
    name_match_score: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    verification_mode: Mapped[str] = mapped_column(
        String(30), default="format_only", nullable=False
    )
    provider_status: Mapped[str] = mapped_column(String(40), default="format_valid", nullable=False)
    card_file_path: Mapped[str | None] = mapped_column(String(255))
    admin_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    admin_note: Mapped[str | None] = mapped_column(Text)
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    founder_profile: Mapped["FounderProfile"] = relationship(back_populates="pan_record")


class Partner(TimestampMixin, Base):
    __tablename__ = "partners"
    __table_args__ = (
        CheckConstraint("partner_type IN ('vc','incubator')", name="ck_partner_type"),
        CheckConstraint(
            "approval_status IN ('pending','approved','rejected')", name="ck_partner_approval"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    org_name: Mapped[str] = mapped_column(String(200), nullable=False)
    partner_type: Mapped[str] = mapped_column(String(20), nullable=False)
    website: Mapped[str | None] = mapped_column(String(255))
    thesis: Mapped[str | None] = mapped_column(Text)
    min_ticket_inr: Mapped[int | None] = mapped_column(Integer)
    max_ticket_inr: Mapped[int | None] = mapped_column(Integer)
    focus_categories: Mapped[list[str] | None] = mapped_column(JSON)
    focus_cities: Mapped[list[str] | None] = mapped_column(JSON)
    approval_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    approved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped["User"] = relationship(back_populates="partner_profile", foreign_keys=[user_id])


class Plan(TimestampMixin, Base):
    __tablename__ = "plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    price_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    billing_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    max_active_ideas: Mapped[int] = mapped_column(Integer, nullable=False)
    max_variants: Mapped[int] = mapped_column(Integer, nullable=False)
    features_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Subscription(TimestampMixin, Base):
    __tablename__ = "subscriptions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active','expired','cancelled','trial')", name="ck_subscription_status"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    plan_id: Mapped[int] = mapped_column(ForeignKey("plans.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reminder_5d_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reminder_expiry_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    plan: Mapped["Plan"] = relationship()


class Payment(TimestampMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("mode IN ('mock','razorpay_test')", name="ck_payment_mode"),
        CheckConstraint(
            "status IN ('created','paid','failed','refunded')", name="ck_payment_status"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    plan_id: Mapped[int] = mapped_column(ForeignKey("plans.id"), nullable=False)
    subscription_id: Mapped[int | None] = mapped_column(ForeignKey("subscriptions.id"))
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    mode: Mapped[str] = mapped_column(String(30), default="mock", nullable=False)
    provider_order_id: Mapped[str | None] = mapped_column(String(120), index=True)
    provider_payment_id: Mapped[str | None] = mapped_column(String(120), index=True)
    provider_signature: Mapped[str | None] = mapped_column(String(255))
    amount_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="created", nullable=False)
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    refunded_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    refund_reason: Mapped[str | None] = mapped_column(Text)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invoice_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    payment_id: Mapped[int] = mapped_column(
        ForeignKey("payments.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    amount_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    gst_inr: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    pdf_path: Mapped[str | None] = mapped_column(String(255))
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Idea(TimestampMixin, Base):
    __tablename__ = "ideas"
    __table_args__ = (
        CheckConstraint(
            "state IN ('draft','submitted','changes_requested','rejected','live','closed',"
            "'verdict_ready','compliance','documents_review','funds_check','funding','launched','archived')",
            name="ck_ideas_state",
        ),
        CheckConstraint("listed_price_inr > 0", name="ck_ideas_price_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    founder_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    slug: Mapped[str] = mapped_column(String(220), unique=True, index=True, nullable=False)
    problem: Mapped[str] = mapped_column(Text, nullable=False)
    solution: Mapped[str] = mapped_column(Text, nullable=False)
    target_age_bands: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    target_cities: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    listed_price_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    video_url: Mapped[str | None] = mapped_column(String(500))
    state: Mapped[str] = mapped_column(String(30), default="draft", nullable=False, index=True)
    public_fields_json: Mapped[dict[str, bool]] = mapped_column(JSON, default=dict, nullable=False)
    moderation_note: Mapped[str | None] = mapped_column(Text)
    moderated_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    moderated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    proof_sha256: Mapped[str | None] = mapped_column(String(64))
    voting_starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    voting_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    extended_once: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    founder: Mapped["User"] = relationship(foreign_keys=[founder_id])
    category: Mapped["Category"] = relationship()
    variants: Mapped[list["IdeaVariant"]] = relationship(
        back_populates="idea", cascade="all, delete-orphan", order_by="IdeaVariant.sort_order"
    )
    media: Mapped[list["IdeaMedia"]] = relationship(
        back_populates="idea", cascade="all, delete-orphan", order_by="IdeaMedia.sort_order"
    )
    test_plan: Mapped["TestPlan | None"] = relationship(
        back_populates="idea", uselist=False, cascade="all, delete-orphan"
    )


class IdeaVariant(Base):
    __tablename__ = "idea_variants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    price_inr: Mapped[int | None] = mapped_column(Integer)
    image_url: Mapped[str | None] = mapped_column(String(500))
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    idea: Mapped["Idea"] = relationship(back_populates="variants")


class IdeaMedia(Base):
    __tablename__ = "idea_media"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), index=True, nullable=False
    )
    file_path: Mapped[str] = mapped_column(String(255), nullable=False)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(60), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    idea: Mapped["Idea"] = relationship(back_populates="media")


class TestPlan(TimestampMixin, Base):
    __test__ = False
    __tablename__ = "test_plans"
    __table_args__ = (
        CheckConstraint("duration_days IN (7, 14, 30)", name="ck_test_plan_duration"),
        CheckConstraint("vote_goal >= 10", name="ck_test_plan_vote_goal"),
        CheckConstraint("pledge_goal >= 1", name="ck_test_plan_pledge_goal"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    vote_goal: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    pledge_goal: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    duration_days: Mapped[int] = mapped_column(Integer, default=14, nullable=False)
    reward_offer_title: Mapped[str | None] = mapped_column(String(160))
    reward_offer_description: Mapped[str | None] = mapped_column(Text)
    reward_offer_type: Mapped[str] = mapped_column(String(40), default="discount", nullable=False)
    reward_top_n: Mapped[int] = mapped_column(Integer, default=10, nullable=False)

    idea: Mapped["Idea"] = relationship(back_populates="test_plan")


class IdeaEvent(Base):
    __tablename__ = "idea_events"
    __table_args__ = (
        CheckConstraint("event_type IN ('view','save','share')", name="ck_idea_event_type"),
        Index("ix_idea_events_idea_type", "idea_id", "event_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    device_id: Mapped[str | None] = mapped_column(String(128))
    event_type: Mapped[str] = mapped_column(String(20), nullable=False)
    referral_code: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Referral(Base):
    __tablename__ = "referrals"
    __table_args__ = (UniqueConstraint("idea_id", "referrer_id", name="uq_referral_idea_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), index=True, nullable=False
    )
    referrer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    verified_responses: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Response(TimestampMixin, Base):
    __tablename__ = "responses"
    __table_args__ = (
        UniqueConstraint("idea_id", "user_id", name="uq_response_idea_user"),
        CheckConstraint("buy_intent IN ('yes','maybe','no')", name="ck_response_buy_intent"),
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_response_rating"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    variant_id: Mapped[int | None] = mapped_column(
        ForeignKey("idea_variants.id", ondelete="SET NULL")
    )
    buy_intent: Mapped[str] = mapped_column(String(10), nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str | None] = mapped_column(String(500))
    is_spam: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    trust_weight: Mapped[float] = mapped_column(Numeric(4, 2), default=1.0, nullable=False)
    device_id: Mapped[str | None] = mapped_column(String(128), index=True)
    ip_hash: Mapped[str | None] = mapped_column(String(128))
    referral_id: Mapped[int | None] = mapped_column(ForeignKey("referrals.id", ondelete="SET NULL"))
    editable_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    price_answer: Mapped["PriceAnswer | None"] = relationship(
        back_populates="response", uselist=False, cascade="all, delete-orphan"
    )


class PriceAnswer(Base):
    __tablename__ = "price_answers"
    __table_args__ = (
        CheckConstraint("too_cheap >= 0", name="ck_pa_too_cheap"),
        CheckConstraint("bargain >= too_cheap", name="ck_pa_bargain"),
        CheckConstraint("getting_expensive >= bargain", name="ck_pa_getting_exp"),
        CheckConstraint("too_expensive >= getting_expensive", name="ck_pa_too_exp"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    response_id: Mapped[int] = mapped_column(
        ForeignKey("responses.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), index=True, nullable=False
    )
    too_cheap: Mapped[int] = mapped_column(Integer, nullable=False)
    bargain: Mapped[int] = mapped_column(Integer, nullable=False)
    getting_expensive: Mapped[int] = mapped_column(Integer, nullable=False)
    too_expensive: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    response: Mapped["Response"] = relationship(back_populates="price_answer")


class Pledge(TimestampMixin, Base):
    __tablename__ = "pledges"
    __table_args__ = (
        UniqueConstraint("idea_id", "user_id", name="uq_pledge_idea_user"),
        CheckConstraint("quantity >= 1 AND quantity <= 5", name="ck_pledge_qty"),
        CheckConstraint(
            "status IN ('pledged','charge_pending','charged_test','cancelled','released')",
            name="ck_pledge_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    response_id: Mapped[int | None] = mapped_column(ForeignKey("responses.id", ondelete="SET NULL"))
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    total_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pledged", nullable=False, index=True)
    status_updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class RewardLedger(Base):
    __tablename__ = "reward_ledger"
    __table_args__ = (Index("ix_reward_ledger_user_created", "user_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_type: Mapped[str | None] = mapped_column(String(40))
    reference_id: Mapped[int | None] = mapped_column(Integer)
    note: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Perk(TimestampMixin, Base):
    __tablename__ = "perks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    points_cost: Mapped[int] = mapped_column(Integer, nullable=False)
    stock: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PerkClaim(Base):
    __tablename__ = "perk_claims"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    perk_id: Mapped[int] = mapped_column(ForeignKey("perks.id"), nullable=False)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    points_spent: Mapped[int] = mapped_column(Integer, nullable=False)
    claim_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="issued", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Badge(Base):
    __tablename__ = "badges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    criteria_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    icon: Mapped[str] = mapped_column(String(40), default="award", nullable=False)


class UserBadge(Base):
    __tablename__ = "user_badges"
    __table_args__ = (UniqueConstraint("user_id", "badge_id", name="uq_user_badge"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    badge_id: Mapped[int] = mapped_column(ForeignKey("badges.id"), nullable=False)
    awarded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class FounderOfferCode(Base):
    __tablename__ = "founder_offer_codes"
    __table_args__ = (UniqueConstraint("idea_id", "user_id", name="uq_offer_idea_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    rank_position: Mapped[int] = mapped_column(Integer, nullable=False)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    offer_title: Mapped[str] = mapped_column(String(160), nullable=False)
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class FraudFlag(Base):
    __tablename__ = "fraud_flags"
    __table_args__ = (
        CheckConstraint("status IN ('open','cleared','confirmed')", name="ck_fraud_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    idea_id: Mapped[int | None] = mapped_column(
        ForeignKey("ideas.id", ondelete="SET NULL"), index=True
    )
    response_id: Mapped[int | None] = mapped_column(
        ForeignKey("responses.id", ondelete="SET NULL"), index=True
    )
    device_fingerprint: Mapped[str | None] = mapped_column(String(128))
    reason_code: Mapped[str] = mapped_column(String(50), nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False, index=True)
    resolved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ScoreSnapshot(Base):
    __tablename__ = "score_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), index=True, nullable=False
    )
    n_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    n_eff: Mapped[float] = mapped_column(Numeric(8, 2), default=0, nullable=False)
    demand_score: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    score_low: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    score_high: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    confidence: Mapped[str] = mapped_column(String(16), default="Low", nullable=False)
    interest_score: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    pledge_score: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    sentiment_score: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    sentiment_note: Mapped[str | None] = mapped_column(String(120))
    price_accept_score: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    engagement_score: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    verdict: Mapped[str] = mapped_column(String(32), default="Not enough data yet", nullable=False)
    reasons_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    suggestions_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    variant_winner_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    price_lab_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class CommentTheme(Base):
    __tablename__ = "comment_themes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), index=True, nullable=False
    )
    bigram: Mapped[str] = mapped_column(String(120), nullable=False)
    count: Mapped[int] = mapped_column(Integer, nullable=False)
    avg_sentiment: Mapped[float] = mapped_column(Numeric(5, 3), nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class CostBenchmark(TimestampMixin, Base):
    __tablename__ = "cost_benchmarks"
    __table_args__ = (
        CheckConstraint("cost_type IN ('unit','setup')", name="ck_cost_benchmark_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"), index=True)
    item_name: Mapped[str] = mapped_column(String(140), nullable=False)
    cost_type: Mapped[str] = mapped_column(String(16), nullable=False)
    low_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    typical_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    high_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_label: Mapped[str] = mapped_column(String(60), default="per unit", nullable=False)
    source_note: Mapped[str] = mapped_column(
        String(255), default="Sample estimate, replace with real quotes", nullable=False
    )
    verified_date: Mapped[date | None] = mapped_column(Date)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class FinancialPlan(TimestampMixin, Base):
    __tablename__ = "financial_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    unit_ingredients_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    unit_packaging_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    unit_labour_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    unit_transport_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    setup_equipment_inr: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    setup_licences_inr: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    setup_design_inr: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    setup_marketing_inr: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    selling_price_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    first_batch_units: Mapped[int] = mapped_column(Integer, default=200, nullable=False)
    safety_buffer_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=20, nullable=False)
    monthly_sales_estimate: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    unit_cost_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    unit_margin_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    break_even_units: Mapped[int | None] = mapped_column(Integer)
    first_batch_cost_inr: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    total_needed_inr: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    payback_months: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    reach_estimate: Mapped[int] = mapped_column(Integer, default=1000, nullable=False)
    risk_results_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)


class ComplianceRule(TimestampMixin, Base):
    __tablename__ = "compliance_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"), index=True)
    licence_name: Mapped[str] = mapped_column(String(180), nullable=False)
    why_needed: Mapped[str] = mapped_column(Text, nullable=False)
    where_to_apply: Mapped[str] = mapped_column(String(200), nullable=False)
    official_url: Mapped[str] = mapped_column(String(500), nullable=False)
    typical_cost: Mapped[str] = mapped_column(String(120), nullable=False)
    typical_time: Mapped[str] = mapped_column(String(120), nullable=False)
    renewal_cycle: Mapped[str] = mapped_column(String(120), nullable=False)
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    last_verified_date: Mapped[date | None] = mapped_column(Date)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class ComplianceProgress(Base):
    __tablename__ = "compliance_progress"
    __table_args__ = (UniqueConstraint("idea_id", "rule_id", name="uq_compliance_idea_rule"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), index=True, nullable=False
    )
    rule_id: Mapped[int] = mapped_column(
        ForeignKey("compliance_rules.id", ondelete="CASCADE"), nullable=False
    )
    is_checked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Document(TimestampMixin, Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','approved','rejected','reupload_requested')",
            name="ck_document_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), index=True, nullable=False
    )
    founder_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    rule_id: Mapped[int | None] = mapped_column(
        ForeignKey("compliance_rules.id", ondelete="SET NULL")
    )
    doc_type: Mapped[str] = mapped_column(String(120), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(80), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)
    reviewer_note: Mapped[str | None] = mapped_column(Text)


class DocumentReview(Base):
    __tablename__ = "document_reviews"
    __table_args__ = (
        CheckConstraint(
            "decision IN ('approved','rejected','reupload_requested')",
            name="ck_doc_review_decision",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    reviewer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    decision: Mapped[str] = mapped_column(String(30), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class FundCheck(Base):
    __tablename__ = "fund_checks"
    __table_args__ = (
        CheckConstraint(
            "mode IN ('self_declared','aa_mock','aa_provider')", name="ck_fund_check_mode"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), index=True, nullable=False
    )
    founder_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    mode: Mapped[str] = mapped_column(String(24), default="self_declared", nullable=False)
    available_amount_inr: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    needed_amount_inr: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    funding_gap_inr: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    consent_id: Mapped[str | None] = mapped_column(String(120))
    label: Mapped[str] = mapped_column(String(60), default="Self declared", nullable=False)
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Scheme(TimestampMixin, Base):
    __tablename__ = "schemes"
    __table_args__ = (CheckConstraint("level IN ('central','state')", name="ck_scheme_level"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(220), unique=True, nullable=False)
    authority: Mapped[str] = mapped_column(String(200), nullable=False)
    level: Mapped[str] = mapped_column(String(16), default="central", nullable=False)
    state: Mapped[str | None] = mapped_column(String(100), index=True)
    sectors_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    categories_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    gender_focus: Mapped[str] = mapped_column(String(30), default="all", nullable=False)
    business_stage: Mapped[str] = mapped_column(String(40), default="all", nullable=False)
    min_amount_inr: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_amount_inr: Mapped[int] = mapped_column(Integer, default=10000000, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    benefits: Mapped[str] = mapped_column(Text, nullable=False)
    documents_needed_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    official_url: Mapped[str] = mapped_column(String(500), nullable=False)
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    last_verified_date: Mapped[date | None] = mapped_column(Date)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class SavedScheme(Base):
    __tablename__ = "saved_schemes"
    __table_args__ = (UniqueConstraint("user_id", "scheme_id", name="uq_saved_scheme_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    scheme_id: Mapped[int] = mapped_column(
        ForeignKey("schemes.id", ondelete="CASCADE"), nullable=False
    )
    idea_id: Mapped[int | None] = mapped_column(ForeignKey("ideas.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PitchPack(Base):
    __tablename__ = "pitch_packs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), index=True, nullable=False
    )
    founder_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    file_path: Mapped[str] = mapped_column(String(255), nullable=False)
    funding_readiness_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    readiness_breakdown_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Introduction(TimestampMixin, Base):
    __tablename__ = "introductions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('requested','accepted','declined','meeting','closed')",
            name="ck_intro_status",
        ),
        UniqueConstraint("idea_id", "partner_id", name="uq_intro_idea_partner"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("ideas.id", ondelete="CASCADE"), index=True, nullable=False
    )
    partner_id: Mapped[int] = mapped_column(
        ForeignKey("partners.id", ondelete="CASCADE"), index=True, nullable=False
    )
    founder_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="requested", nullable=False, index=True)
    founder_reply: Mapped[str | None] = mapped_column(String(500))


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint("channel IN ('in_app','email','both')", name="ck_notif_channel"),
        Index("ix_notifications_user_read", "user_id", "is_read"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    link_url: Mapped[str | None] = mapped_column(String(300))
    channel: Mapped[str] = mapped_column(String(16), default="both", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_entity", "entity_type", "entity_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64))
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value_json: Mapped[Any] = mapped_column(JSON, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    updated_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
