from datetime import UTC, datetime, timedelta

from app.api.v1.payments import run_subscription_reminders
from app.db.models import Notification, Subscription
from app.integrations.payments import compute_razorpay_signature
from tests.conftest import make_user


def test_plans_seeded_and_admin_editable(client, db):
    res = client.get("/api/v1/plans")
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) == 2
    assert items[0]["code"] == "basic" and items[0]["price_inr"] == 199
    assert items[1]["code"] == "pro" and items[1]["price_inr"] == 499

    _, founder_h = make_user(
        db, email="f@plan.in", phone="+919000100001", full_name="Founder", role="founder"
    )
    _, admin_h = make_user(
        db, email="a@plan.in", phone="+919000100002", full_name="Admin", role="super_admin"
    )
    assert (
        client.patch(
            f"/api/v1/plans/{items[0]['id']}", headers=founder_h, json={"price_inr": 99}
        ).status_code
        == 403
    )
    upd = client.patch(f"/api/v1/plans/{items[0]['id']}", headers=admin_h, json={"price_inr": 249})
    assert upd.status_code == 200
    assert upd.json()["plan"]["price_inr"] == 249


def test_mock_payment_idempotency_subscription_invoice_pdf_and_refund(client, db):
    founder, founder_h = make_user(
        db, email="pay@f.in", phone="+919000200001", full_name="Meera Nair", role="founder"
    )
    _, admin_h = make_user(
        db, email="adm@f.in", phone="+919000200002", full_name="Super Admin", role="super_admin"
    )
    plans = client.get("/api/v1/plans").json()["items"]
    pro_id = next(p["id"] for p in plans if p["code"] == "pro")

    # Free trial off by default
    trial = client.post("/api/v1/payments/trial", headers=founder_h)
    assert trial.status_code == 403

    # Idempotent checkout
    c1 = client.post(
        "/api/v1/payments/checkout",
        headers=founder_h,
        json={"plan_id": pro_id, "idempotency_key": "idem-001"},
    )
    assert c1.status_code == 201
    c2 = client.post(
        "/api/v1/payments/checkout",
        headers=founder_h,
        json={"plan_id": pro_id, "idempotency_key": "idem-001"},
    )
    assert c2.json()["payment_id"] == c1.json()["payment_id"]
    assert c2.json()["idempotent_replay"] is True

    # Verify mock payment
    v1 = client.post(
        "/api/v1/payments/verify",
        headers=founder_h,
        json={
            "payment_id": c1.json()["payment_id"],
            "provider_order_id": c1.json()["provider_order_id"],
            "provider_payment_id": "pay_mock_12345",
            "provider_signature": "mock_sig",
        },
    )
    assert v1.status_code == 200
    assert v1.json()["paid"] is True
    assert v1.json()["invoice_number"].startswith("I2P-")

    # Replay verification is idempotent
    v2 = client.post(
        "/api/v1/payments/verify",
        headers=founder_h,
        json={
            "payment_id": c1.json()["payment_id"],
            "provider_order_id": c1.json()["provider_order_id"],
            "provider_payment_id": "pay_mock_12345",
            "provider_signature": "mock_sig",
        },
    )
    assert v2.status_code == 200
    assert v2.json()["idempotent_replay"] is True

    # Download invoice PDF
    inv_id = v1.json()["invoice_id"]
    pdf_res = client.get(f"/api/v1/payments/invoices/{inv_id}/pdf", headers=founder_h)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF-")

    # Subscription reminders (5 days before and on expiry)
    sub = db.query(Subscription).filter(Subscription.user_id == founder.id).first()
    sub.ends_at = datetime.now(UTC) + timedelta(days=3)
    db.commit()
    rem1 = run_subscription_reminders(db)
    assert rem1["sent_5d_reminders"] == 1

    sub.ends_at = datetime.now(UTC) - timedelta(hours=1)
    db.commit()
    rem2 = run_subscription_reminders(db)
    assert rem2["sent_expiry_reminders"] == 1
    assert db.query(Notification).filter(Notification.user_id == founder.id).count() >= 3

    # Admin mock refund
    ref = client.post(
        f"/api/v1/payments/{c1.json()['payment_id']}/refund",
        headers=admin_h,
        json={"reason": "Customer requested cancellation"},
    )
    assert ref.status_code == 200
    assert ref.json()["refunded"] is True


def test_razorpay_signature_hmac_helper():
    sig = compute_razorpay_signature("order_123", "pay_456", "test_secret")
    assert len(sig) == 64
    assert sig == compute_razorpay_signature("order_123", "pay_456", "test_secret")
