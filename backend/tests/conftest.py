import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from alembic.config import Config
from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.core.security import create_access_token, hash_password
from app.db.models import FounderProfile, Partner, User
from app.db.session import get_db
from app.main import app
from app.services.settings_service import ensure_default_settings

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL") or get_settings().test_database_url
test_engine = create_engine(TEST_DB_URL, pool_pre_ping=True, future=True)
TestingSessionLocal = sessionmaker(
    bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False
)


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    limiter.enabled = False
    with test_engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
        conn.commit()
    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", TEST_DB_URL)
    os.environ["DATABASE_URL"] = TEST_DB_URL
    os.environ["ENV"] = "test"
    get_settings.cache_clear()
    command.upgrade(alembic_cfg, "head")
    yield
    test_engine.dispose()


@pytest.fixture()
def db() -> Session:
    session = TestingSessionLocal()
    # Truncate all app tables cleanly between tests
    tables = [
        "audit_log",
        "notifications",
        "introductions",
        "pitch_packs",
        "saved_schemes",
        "schemes",
        "fund_checks",
        "document_reviews",
        "documents",
        "compliance_progress",
        "compliance_rules",
        "financial_plans",
        "cost_benchmarks",
        "comment_themes",
        "score_snapshots",
        "fraud_flags",
        "founder_offer_codes",
        "user_badges",
        "badges",
        "perk_claims",
        "perks",
        "reward_ledger",
        "pledges",
        "price_answers",
        "responses",
        "referrals",
        "idea_events",
        "test_plans",
        "idea_media",
        "idea_variants",
        "ideas",
        "categories",
        "invoices",
        "payments",
        "subscriptions",
        "plans",
        "partners",
        "pan_records",
        "founder_profiles",
        "devices",
        "refresh_tokens",
        "otp_codes",
        "users",
        "settings",
    ]
    session.execute(text(f"TRUNCATE TABLE {', '.join(tables)} RESTART IDENTITY CASCADE"))
    session.commit()
    ensure_default_settings(session)
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db: Session):
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def make_user(
    db: Session,
    *,
    email: str,
    phone: str,
    full_name: str,
    role: str,
    verified: bool = True,
    password: str = "StrongPass123",
    partner_approved: bool = True,
) -> tuple[User, dict[str, str]]:
    user = User(
        email=email,
        phone=phone,
        full_name=full_name,
        password_hash=hash_password(password),
        role=role,
        email_verified=verified,
        phone_verified=verified,
        city="Chennai",
        state="Tamil Nadu",
    )
    db.add(user)
    db.flush()
    if role == "founder":
        db.add(FounderProfile(user_id=user.id, city="Chennai", state="Tamil Nadu"))
    elif role == "partner":
        db.add(
            Partner(
                user_id=user.id,
                org_name=f"{full_name} Capital",
                partner_type="vc",
                website="https://example.org",
                approval_status="approved" if partner_approved else "pending",
            )
        )
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.role)
    return user, {"Authorization": f"Bearer {token}"}
