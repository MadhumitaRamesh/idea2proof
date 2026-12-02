from datetime import UTC, datetime, timedelta

from app.api.v1.plans import ensure_default_plans
from app.db.models import Category, FraudFlag, Idea, IdeaVariant, Plan, Subscription, TestPlan
from app.services.idea_lifecycle import ensure_default_categories
from app.services.pledge_service import resolve_pledges_on_close
from tests.conftest import make_user


def _make_live_idea(db, founder, title="Cold Pressed Coconut Oil"):
    ensure_default_categories(db)
    ensure_default_plans(db)
    cat = db.query(Category).filter(Category.slug == "food-and-beverage").first()
    plan = db.query(Plan).filter(Plan.code == "pro").first()
    now = datetime.now(UTC)
    db.add(
        Subscription(
            user_id=founder.id,
            plan_id=plan.id,
            status="active",
            starts_at=now,
            ends_at=now + timedelta(days=30),
        )
    )
    idea = Idea(
        founder_id=founder.id,
        category_id=cat.id,
        title=title,
        slug=f"slug-{founder.id}-{abs(hash(title)) % 100000}",
        problem="Most supermarket oils are refined and lose natural aroma and nutrition quickly.",
        solution="Wood-pressed single-origin Pollachi coconut oil bottled in UV glass jars weekly.",
        target_age_bands=["25-34", "35-44"],
        target_cities=["Chennai", "Coimbatore"],
        listed_price_inr=350,
        state="live",
        voting_starts_at=now - timedelta(days=8),
        voting_ends_at=now + timedelta(days=6),
    )
    db.add(idea)
    db.flush()
    v1 = IdeaVariant(idea_id=idea.id, name="500ml Glass", description="Standard jar", price_inr=350)
    v2 = IdeaVariant(idea_id=idea.id, name="1L Family", description="Value jar", price_inr=650)
    db.add_all([v1, v2])
    db.add(
        TestPlan(
            idea_id=idea.id,
            vote_goal=10,
            pledge_goal=1,
            duration_days=14,
            reward_offer_title="15% launch discount",
            reward_top_n=5,
        )
    )
    db.commit()
    db.refresh(idea)
    return idea, v1, v2


def test_explore_responses_pledges_referrals_rewards_and_fraud(client, db):
    founder, f_h = make_user(
        db, email="f@exp.in", phone="+919000400001", full_name="Founder A", role="founder"
    )
    voter1, v1_h = make_user(
        db, email="v1@exp.in", phone="+919000400002", full_name="Voter One", role="voter"
    )
    voter2, v2_h = make_user(
        db, email="v2@exp.in", phone="+919000400003", full_name="Voter Two", role="voter"
    )
    _, partner_h = make_user(
        db, email="p@exp.in", phone="+919000400004", full_name="Partner P", role="partner"
    )

    idea, var1, _ = _make_live_idea(db, founder)

    # Explore search + filter works
    exp = client.get("/api/v1/explore?category=food-and-beverage&city=Chennai&q=Coconut")
    assert exp.status_code == 200
    assert exp.json()["total"] == 1

    # Founder blocked from responding to own idea
    own = client.post(
        "/api/v1/responses",
        headers=f_h,
        json={
            "idea_id": idea.id,
            "variant_id": var1.id,
            "buy_intent": "yes",
            "rating": 5,
            "price_answers": {
                "too_cheap": 150,
                "bargain": 280,
                "getting_expensive": 400,
                "too_expensive": 550,
            },
        },
    )
    assert own.status_code == 403
    assert own.json()["error"]["code"] == "OWN_IDEA_FORBIDDEN"

    # Partner blocked from voter response routes
    part = client.post(
        "/api/v1/responses",
        headers=partner_h,
        json={
            "idea_id": idea.id,
            "buy_intent": "yes",
            "rating": 5,
            "price_answers": {
                "too_cheap": 150,
                "bargain": 280,
                "getting_expensive": 400,
                "too_expensive": 550,
            },
        },
    )
    assert part.status_code == 403

    # Voter 1 creates share referral link
    share = client.post(f"/api/v1/explore/{idea.id}/share", headers=v1_h)
    assert share.status_code == 200
    ref_code = share.json()["referral_code"]

    # Voter 2 responds with >=15 word comment + pledge + referral code
    r2 = client.post(
        "/api/v1/responses",
        headers={**v2_h, "X-Device-Id": "dev-voter-2"},
        json={
            "idea_id": idea.id,
            "variant_id": var1.id,
            "buy_intent": "yes",
            "rating": 5,
            "comment": "I love wood pressed Pollachi coconut oil in glass jars because plastic ruins the aroma over time.",
            "price_answers": {
                "too_cheap": 150,
                "bargain": 300,
                "getting_expensive": 420,
                "too_expensive": 550,
            },
            "pledge_quantity": 2,
            "referral_code": ref_code,
        },
    )
    assert r2.status_code == 201
    # +10 quality comment + 20 pledge = 30 points
    assert r2.json()["points_awarded"] == 30
    assert r2.json()["pledge_notice"] == "You are promising to buy. You are not paying now."

    # Voter 1 got +5 referral points
    dash1 = client.get("/api/v1/rewards/dashboard", headers=v1_h).json()
    assert dash1["summary"]["points_balance"] == 5

    # Voter 2 can edit within 24 hours
    edit2 = client.post(
        "/api/v1/responses",
        headers=v2_h,
        json={
            "idea_id": idea.id,
            "variant_id": var1.id,
            "buy_intent": "yes",
            "rating": 4,
            "comment": "Updated thoughtful review with more than fifteen words describing why glass bottles matter for fresh oils.",
            "price_answers": {
                "too_cheap": 150,
                "bargain": 290,
                "getting_expensive": 410,
                "too_expensive": 540,
            },
        },
    )
    assert edit2.status_code == 201
    assert edit2.json()["updated"] is True

    # Closing voting resolves pledges -> charge_pending (pledge goal = 1 met!) and issues offer codes
    res_close = resolve_pledges_on_close(db, idea)
    db.commit()
    assert res_close["goal_met"] is True
    assert res_close["new_status"] == "charge_pending"
    assert res_close["offers_issued"] == 1

    pledges2 = client.get("/api/v1/pledges/mine", headers=v2_h).json()
    assert pledges2["items"][0]["status"] == "charge_pending"

    # Fraud check: spam comment gets 0 points and flagged multi-account device gets weight 0
    db.add(
        FraudFlag(
            user_id=voter1.id,
            device_fingerprint="shared-dev",
            reason_code="multi_account_device",
            details="Test flag",
            status="open",
        )
    )
    db.commit()
    r1 = client.post(
        "/api/v1/responses",
        headers={**v1_h, "X-Device-Id": "shared-dev"},
        json={
            "idea_id": idea.id,
            "buy_intent": "yes",
            "rating": 5,
            "comment": "BUY NOW http://spam.example",
            "price_answers": {
                "too_cheap": 100,
                "bargain": 200,
                "getting_expensive": 300,
                "too_expensive": 400,
            },
        },
    )
    assert r1.status_code == 201
    assert r1.json()["is_flagged"] is True
    assert r1.json()["is_spam"] is True
    assert r1.json()["trust_weight"] == 0.0
    assert r1.json()["points_awarded"] == 0
