from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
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

    # Integrations
    email_mode: Literal["smtp", "console"] = "smtp"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = False
    email_from: str = "no-reply@idea2proof.local"

    sms_mode: Literal["console", "twilio_verify"] = "console"
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_verify_service_sid: str = ""

    pan_mode: Literal["format_only", "sandbox_api"] = "format_only"
    pan_api_url: str = ""
    pan_api_key: str = ""

    payment_mode: Literal["mock", "razorpay_test"] = "mock"
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""

    funds_mode: Literal["self_declared", "aa_mock", "aa_provider"] = "self_declared"
    aa_provider_base_url: str = ""
    aa_provider_client_id: str = ""
    aa_provider_client_secret: str = ""
    aa_provider_api_key: str = ""

    enable_free_trial: bool = False
    enable_comment_summarizer: bool = False
    rate_limit_enabled: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
