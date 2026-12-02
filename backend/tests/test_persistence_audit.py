"""R6 Database Persistence Integration Audit.

Verifies that core user actions across every module persist cleanly to PostgreSQL
and survive across fresh authenticated API requests (no in-memory or fake state).
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.models import (
    FounderProfile,
    Idea,
    Partner,
    Plan,
    Subscription,
    User,
)
from app.services.compliance import ensure_default_compliance_rules
from app.services.idea_lifecycle import ensure_default_categories
from app.services.schemes import ensure_default_schemes
from app.services.scoring import recompute_and_store_snapshot


def _make_user(db: Session, email: str, phone: str, role: str, name: str) -> tuple[User, dict]:
    u = User(
        email=email,
        phone=phone,
        full_name=name,
        password_hash=hash_password("PersistPass123"),
        role=role,
        email_verified=True,
        phone_verified=True,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    token = create_access_token(u.id, u.role)
    return u, {"Authorization": f"Bearer {token}"}


def test_full_platform_database_persistence_roundtrip(client, db: Session):
    ensure_default_categories(db)
    ensure_default_compliance_rules(db)
    ensure_default_schemes(db)

    # Ensure Pro plan exists
    plan = db.query(Plan).filter(Plan.code == "pro").first()
    if not plan:
        plan = Plan(
            code="pro",
            name="Pro",
            description="Pro founder plan",
            price_inr=499,
            billing_days=30,
            max_active_ideas=3,
            max_variants=3,
            features_json={"demand_score": True, "funding_hub": True},
        )
        db.add(plan)
        db.commit()
        db.refresh(plan)

    founder, f_hdr = _make_user(
        db, "persist_founder@example.com", "+919840011101", "founder", "Persist Founder"
    )
    voter, v_hdr = _make_user(
        db, "persist_voter@example.com", "+919840011102", "voter", "Persist Voter"
    )
    partner_u, p_hdr = _make_user(
        db, "persist_partner@example.com", "+919840011103", "partner", "Persist Partner"
    )
    verifier, ver_hdr = _make_user(
        db, "persist_verifier@example.com", "+919840011104", "verifier", "Persist Verifier"
    )

    # Founder profile + active subscription
    fp = FounderProfile(
        user_id=founder.id,
        city="Chennai",
        state="Tamil Nadu",
        verification_status="approved",
        verified_by_id=verifier.id,
        verified_at=datetime.now(UTC),
    )
    db.add(fp)
    db.add(
        Subscription(
            user_id=founder.id,
            plan_id=plan.id,
            status="active",
            starts_at=datetime.now(UTC) - timedelta(days=1),
            ends_at=datetime.now(UTC) + timedelta(days=29),
        )
    )
    db.add(
        Partner(
            user_id=partner_u.id,
            org_name="Persist Ventures",
            partner_type="vc",
            website="https://persist.example.com",
            approval_status="approved",
            approved_by_id=verifier.id,
            approved_at=datetime.now(UTC),
        )
    )
    db.commit()

    # 1. Profile, Notification prefs, and Privacy settings persist
    r = client.patch(
        "/api/v1/users/me/profile",
        json={"full_name": "Updated Persist Founder", "city": "Coimbatore"},
        headers=f_hdr,
    )
    assert r.status_code == 200
    assert (
        client.get("/api/v1/users/me", headers=f_hdr).json()["user"]["full_name"]
        == "Updated Persist Founder"
    )

    r = client.patch(
        "/api/v1/users/me/notifications-settings",
        json={
            "notification_daily_cap": 3,
            "email_notifications": True,
            "in_app_notifications": False,
        },
        headers=f_hdr,
    )
    assert r.status_code == 200
    me_after = client.get("/api/v1/users/me", headers=f_hdr).json()["user"]
    assert me_after["notification_daily_cap"] == 3
    assert me_after["in_app_notifications"] is False

    r = client.patch(
        "/api/v1/users/me/privacy",
        json={"privacy_public_profile": False},
        headers=f_hdr,
    )
    assert r.status_code == 200
    assert (
        client.get("/api/v1/users/me", headers=f_hdr).json()["user"]["privacy_public_profile"]
        is False
    )

    # 2. Idea creation + persistence
    r = client.post(
        "/api/v1/ideas",
        json={
            "title": "Artisanal Filter Coffee Decoction Pouches",
            "category_slug": "food-and-beverage",
            "problem": "Busy urban coffee drinkers want authentic South Indian filter coffee without 20 minutes of brewing.",
            "solution": "Small-batch Chikmagalur Arabica cold-extracted decoction in single-serve recyclable pouches.",
            "target_age_bands": ["25-34", "35-44"],
            "target_cities": ["Chennai", "Bengaluru"],
            "listed_price_inr": 299,
            "variants": [
                {
                    "name": "80-20 Classic Chicory",
                    "description": "Traditional brass-filter blend",
                    "price_inr": 299,
                },
                {
                    "name": "100% Pure Arabica",
                    "description": "Zero chicory estate roast",
                    "price_inr": 349,
                },
            ],
            "test_plan": {"vote_goal": 20, "pledge_goal": 5, "duration_days": 14},
        },
        headers=f_hdr,
    )
    assert r.status_code == 201, r.text
    idea_id = r.json()["idea"]["id"]
    variant_id = r.json()["idea"]["variants"][0]["id"]

    # Promote idea directly to live for voter response + pledge persistence check
    idea = db.get(Idea, idea_id)
    idea.state = "live"
    idea.published_at = datetime.now(UTC)
    idea.closes_at = datetime.now(UTC) + timedelta(days=14)
    db.commit()

    # 3. Voter save, share, response, pledge & rewards persist
    assert client.post(f"/api/v1/explore/{idea_id}/save", headers=v_hdr).json()["saved"] is True
    share_res = client.post(f"/api/v1/explore/{idea_id}/share", headers=v_hdr)
    assert share_res.status_code == 200
    assert share_res.json()["referral_code"]

    resp = client.post(
        "/api/v1/responses",
        json={
            "idea_id": idea_id,
            "variant_id": variant_id,
            "buy_intent": "yes",
            "rating": 5,
            "price_answers": {
                "too_cheap": 120,
                "bargain": 240,
                "getting_expensive": 340,
                "too_expensive": 450,
            },
            "comment": "Love authentic filter coffee pouches for weekday mornings!",
            "pledge_quantity": 2,
        },
        headers=v_hdr,
    )
    assert resp.status_code == 201, resp.text
    assert len(client.get("/api/v1/pledges/mine", headers=v_hdr).json()["items"]) == 1

    rewards = client.get("/api/v1/rewards/dashboard", headers=v_hdr).json()
    assert len(rewards["ledger"]) > 0
    assert sum(e["points"] for e in rewards["ledger"]) > 0

    # 4. Financial plan, Compliance progress, Funds check, Saved scheme
    snap = recompute_and_store_snapshot(db, idea_id)
    snap.demand_score = 84.0
    snap.verdict = "Go"
    snap.confidence = "High"
    idea = db.get(Idea, idea_id)
    idea.state = "funds_check"
    db.commit()

    fin_res = client.put(
        f"/api/v1/financials/{idea_id}",
        json={
            "selling_price_inr": 299,
            "first_batch_units": 500,
            "unit_ingredients_inr": 90,
            "unit_packaging_inr": 25,
            "unit_labour_inr": 20,
            "unit_transport_inr": 15,
            "setup_equipment_inr": 45000,
            "setup_licences_inr": 15000,
            "setup_design_inr": 10000,
            "setup_marketing_inr": 20000,
            "buffer_pct": 15,
        },
        headers=f_hdr,
    )
    assert fin_res.status_code == 200, fin_res.text
    assert client.get(f"/api/v1/financials/{idea_id}", headers=f_hdr).json()["plan"] is not None

    comp = client.get(f"/api/v1/compliance/ideas/{idea_id}", headers=f_hdr).json()
    first_rule_id = comp["items"][0]["id"]
    upd_comp = client.put(
        f"/api/v1/compliance/ideas/{idea_id}/rules/{first_rule_id}",
        json={"is_checked": True, "notes": "Applied on portal"},
        headers=f_hdr,
    )
    assert upd_comp.status_code == 200
    comp_after = client.get(f"/api/v1/compliance/ideas/{idea_id}", headers=f_hdr).json()
    assert any(
        item["id"] == first_rule_id and item["is_checked"] is True for item in comp_after["items"]
    )

    funds_res = client.post(
        f"/api/v1/funds/ideas/{idea_id}/check",
        json={"mode": "self_declared", "available_amount_inr": 50000},
        headers=f_hdr,
    )
    assert funds_res.status_code == 201
    assert (
        client.get(f"/api/v1/funds/ideas/{idea_id}", headers=f_hdr).json()["latest_check"][
            "available_amount_inr"
        ]
        == 50000
    )

    schemes_resp = client.get("/api/v1/schemes", headers=f_hdr).json()
    assert len(schemes_resp["items"]) > 0
    assert len(schemes_resp["available_states"]) > 0
    scheme_id = schemes_resp["items"][0]["id"]
    save_s = client.post(f"/api/v1/schemes/{scheme_id}/save", headers=f_hdr)
    assert save_s.status_code == 200
    assert save_s.json()["saved"] is True

    # Verify saved state persists on next GET
    schemes_again = client.get("/api/v1/schemes", headers=f_hdr).json()["items"]
    assert any(s["id"] == scheme_id and s["is_saved"] is True for s in schemes_again)
