from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    env: Literal["development", "test", "production"] = "development"
    app_name: str = "Idea2Proof"
    api_prefix: str = "/api/v1"
    frontend_url: str = "http://localhost:5173"
    backend_url: str = "http://localhost:8000"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = (
        "postgresql+psycopg://idea2proof:idea2proof_dev_password@localhost:5432/idea2proof"
    )
    test_database_url: str = (
        "postgresql+psycopg://idea2proof:idea2proof_dev_password@localhost:5432/idea2proof_test"
    )

    jwt_secret_key: str = Field(
        default="dev-only-change-me-in-production-use-64-random-chars-minimum"
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 14
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    field_encryption_key: str = "Zm9vYmFyYmF6cXV4cXV1eGNvcmdlZ3JhdWx0Z2FycGx5d2E="

    upload_dir: str = str(ROOT_DIR / "backend" / "uploads")
    max_upload_mb: int = 5

    # Email (SMTP — supports SMTP_USER/SMTP_USERNAME, SMTP_STARTTLS/SMTP_USE_TLS, SMTP_FROM/EMAIL_FROM)
    email_mode: Literal["smtp", "console"] = "smtp"
    smtp_host: str = ""
    smtp_port: int = 1025
    smtp_user: str = Field(
        default="",
        validation_alias=AliasChoices("SMTP_USER", "SMTP_USERNAME"),
    )
    smtp_password: str = ""
    smtp_starttls: bool = Field(
        default=False,
        validation_alias=AliasChoices("SMTP_STARTTLS", "SMTP_USE_TLS"),
    )
    smtp_from: str = Field(
        default="no-reply@idea2proof.local",
        validation_alias=AliasChoices("SMTP_FROM", "EMAIL_FROM"),
    )

    # Phone OTP Integration: console | twilio_verify | msg91
    sms_mode: Literal["console", "twilio_verify", "msg91"] = "console"
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_verify_service_sid: str = ""
    msg91_auth_key: str = ""
    msg91_template_id: str = ""

    # PAN Verification
    pan_mode: Literal["format_only", "sandbox_api"] = "format_only"
    pan_api_url: str = ""
    pan_api_key: str = ""

    # Payments
    payment_mode: Literal["mock", "razorpay_test"] = "mock"
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""

    # Funds Check / Account Aggregator
    funds_mode: Literal["self_declared", "aa_mock", "aa_provider"] = "self_declared"
    aa_provider_base_url: str = ""
    aa_provider_client_id: str = ""
    aa_provider_client_secret: str = ""
    aa_provider_api_key: str = ""

    # Bootstrap Admin (first run only, when no admin exists)
    bootstrap_admin_email: str = ""
    bootstrap_admin_password: str = ""
    bootstrap_admin_name: str = "Bootstrap Super Admin"
    allow_bootstrap_admin_in_prod: bool = False

    enable_free_trial: bool = False
    enable_comment_summarizer: bool = False
    rate_limit_enabled: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def is_real_smtp_configured(self) -> bool:
        host = (self.smtp_host or "").strip().lower()
        return (
            self.email_mode == "smtp"
            and bool(host)
            and host not in ("localhost", "127.0.0.1", "mailpit")
        )

    def get_startup_warnings(self) -> list[str]:
        warnings: list[str] = []
        if self.email_mode == "smtp" and self.is_real_smtp_configured:
            if not self.smtp_user or not self.smtp_password:
                warnings.append(
                    f"SMTP_HOST='{self.smtp_host}' is set, but SMTP_USER or SMTP_PASSWORD is missing. Real email delivery may fail."
                )
        if self.sms_mode == "twilio_verify":
            missing = [
                k
                for k, v in (
                    ("TWILIO_ACCOUNT_SID", self.twilio_account_sid),
                    ("TWILIO_AUTH_TOKEN", self.twilio_auth_token),
                    ("TWILIO_VERIFY_SERVICE_SID", self.twilio_verify_service_sid),
                )
                if not v
            ]
            if missing:
                warnings.append(
                    f"SMS_MODE='twilio_verify' is selected, but missing env vars: {', '.join(missing)}."
                )
        elif self.sms_mode == "msg91":
            missing = [
                k
                for k, v in (
                    ("MSG91_AUTH_KEY", self.msg91_auth_key),
                    ("MSG91_TEMPLATE_ID", self.msg91_template_id),
                )
                if not v
            ]
            if missing:
                warnings.append(
                    f"SMS_MODE='msg91' is selected, but missing env vars: {', '.join(missing)}."
                )
        if self.payment_mode == "razorpay_test":
            if not self.razorpay_key_id or not self.razorpay_key_secret:
                warnings.append(
                    "PAYMENT_MODE='razorpay_test' is selected, but RAZORPAY_KEY_ID or RAZORPAY_KEY_SECRET is missing."
                )
        return warnings


@lru_cache
def get_settings() -> Settings:
    return Settings()
