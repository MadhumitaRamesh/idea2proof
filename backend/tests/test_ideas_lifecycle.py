import io
from datetime import UTC, datetime, timedelta

from PIL import Image

from app.db.models import Idea, Plan, Subscription
from tests.conftest import make_user


def _give_active_plan(db, user, code="pro"):
    from app.api.v1.plans import ensure_default_plans

    ensure_default_plans(db)
    plan = db.query(Plan).filter(Plan.code == code).first()
    now = datetime.now(UTC)
    db.add(
        Subscription(
            user_id=user.id,
            plan_id=plan.id,
            status="active",
            starts_at=now,
            ends_at=now + timedelta(days=30),
        )
    )
    db.commit()


def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (40, 40), color=(176, 122, 91)).save(buf, format="PNG")
    return buf.getvalue()


def test_idea_wizard_quality_subscription_gate_media_and_moderation(client, db):
    founder, f_h = make_user(
        db, email="f@idea.in", phone="+919000300001", full_name="Kavya Menon", role="founder"
    )
    _, mod_h = make_user(
        db, email="m@idea.in", phone="+919000300002", full_name="Mod User", role="moderator"
    )
    _, voter_h = make_user(
        db, email="v@idea.in", phone="+919000300003", full_name="Voter User", role="voter"
    )

    cats = client.get("/api/v1/ideas/categories").json()["items"]
    assert len(cats) >= 7

    # Create idea with short description (triggers hard quality error)
    draft_res = client.post(
        "/api/v1/ideas",
        headers=f_h,
        json={
            "title": "Millet Filter Coffee Cookies",
            "category_slug": "bakery",
            "problem": "Too short",
            "solution": "Also short",
            "target_age_bands": [],
            "target_cities": [],
            "listed_price_inr": 249,
            "variants": [
                {"name": "Classic Jaggery", "description": "Roasted ragi with filter coffee"}
            ],
        },
    )
    assert draft_res.status_code == 201
    idea_id = draft_res.json()["idea"]["id"]
    assert draft_res.json()["quality"]["can_submit"] is False

    # Cannot submit without active subscription
    sub_blocked = client.post(f"/api/v1/ideas/{idea_id}/submit", headers=f_h)
    assert sub_blocked.status_code == 402

    # Activate Pro plan
    _give_active_plan(db, founder, "pro")

    # Still blocked by hard quality errors
    q_blocked = client.post(f"/api/v1/ideas/{idea_id}/submit", headers=f_h)
    assert q_blocked.status_code == 400
    assert q_blocked.json()["error"]["code"] == "QUALITY_CHECK_FAILED"

    # Update with rich details
    upd = client.patch(
        f"/api/v1/ideas/{idea_id}",
        headers=f_h,
        json={
            "problem": "Urban Indian coffee lovers want an evening biscuit without refined maida or white sugar.",
            "solution": "Small-batch ragi and South Indian filter decoction cookies sweetened with palm jaggery and cold-pressed coconut oil.",
            "target_age_bands": ["25-34", "35-44"],
            "target_cities": ["Chennai", "Bengaluru"],
            "variants": [
                {
                    "name": "Classic Jaggery",
                    "description": "Ragi + chicory filter coffee + palm jaggery",
                    "price_inr": 249,
                },
                {
                    "name": "Cardamom Roast",
                    "description": "Ragi + dark roast coffee + green cardamom",
                    "price_inr": 279,
                },
            ],
        },
    )
    assert upd.status_code == 200
    assert upd.json()["quality"]["can_submit"] is True

    # Upload a valid PNG image & verify fake image rejected
    bad_up = client.post(
        f"/api/v1/media/ideas/{idea_id}",
        headers=f_h,
        files={"file": ("fake.png", b"not-a-real-png", "image/png")},
    )
    assert bad_up.status_code == 400

    good_up = client.post(
        f"/api/v1/media/ideas/{idea_id}",
        headers=f_h,
        files={"file": ("cookie.png", _make_png_bytes(), "image/png")},
    )
    assert good_up.status_code == 201
    media_url = good_up.json()["media"]["url"]
    assert client.get(media_url).status_code == 200

    # Submit idea -> SHA-256 proof saved
    sub_ok = client.post(f"/api/v1/ideas/{idea_id}/submit", headers=f_h)
    assert sub_ok.status_code == 200
    assert sub_ok.json()["idea"]["state"] == "submitted"
    assert len(sub_ok.json()["idea"]["proof_sha256"]) == 64

    # Voter blocked from moderation queue
    assert client.get("/api/v1/admin/moderation/ideas", headers=voter_h).status_code == 403

    # Moderator approves -> goes live
    queue = client.get("/api/v1/admin/moderation/ideas", headers=mod_h)
    assert queue.status_code == 200
    assert queue.json()["total"] == 1

    approve = client.post(
        f"/api/v1/admin/moderation/ideas/{idea_id}/decision",
        headers=mod_h,
        json={"decision": "approve", "note": "Looks clear and specific"},
    )
    assert approve.status_code == 200
    assert approve.json()["idea"]["state"] == "live"

    # Early close blocked before day 7
    early = client.post(f"/api/v1/ideas/{idea_id}/close", headers=f_h)
    assert early.status_code == 400
    assert early.json()["error"]["code"] == "EARLY_CLOSE_TOO_SOON"

    # Single extension allowed, second blocked
    ext1 = client.post(f"/api/v1/ideas/{idea_id}/extend", headers=f_h, json={"extra_days": 5})
    assert ext1.status_code == 200
    ext2 = client.post(f"/api/v1/ideas/{idea_id}/extend", headers=f_h, json={"extra_days": 2})
    assert ext2.status_code == 400
    assert ext2.json()["error"]["code"] == "ALREADY_EXTENDED"

    # After day 7, early close succeeds
    idea_row = db.get(Idea, idea_id)
    idea_row.voting_starts_at = datetime.now(UTC) - timedelta(days=8)
    db.commit()
    closed = client.post(f"/api/v1/ideas/{idea_id}/close", headers=f_h)
    assert closed.status_code == 200
    assert closed.json()["idea"]["state"] == "closed"
