import json
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Header, Request, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.plans import ensure_default_plans, serialize_plan
from app.core.config import get_settings
from app.core.deps import get_client_ip, require_founder, require_super_admin
from app.core.errors import AppError
from app.db.models import Invoice, Payment, Plan, Subscription, User
from app.db.session import get_db
from app.integrations.payments import (
    create_payment_order,
    verify_payment_signature,
    verify_razorpay_webhook_signature,
)
from app.services.audit import record_audit
from app.services.file_storage import resolve_stored_file
from app.services.notifications import send_notification
from app.services.pdf import generate_invoice_pdf
from app.services.settings_service import get_setting

router = APIRouter(prefix="/payments", tags=["payments"])


class CheckoutRequest(BaseModel):
    plan_id: int
    idempotency_key: str | None = Field(default=None, max_length=120)


class VerifyPaymentRequest(BaseModel):
    payment_id: int
    provider_order_id: str
    provider_payment_id: str
    provider_signature: str = ""


class RefundRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


def _next_invoice_number(db: Session) -> str:
    year = datetime.now(UTC).year
    count = db.query(func.count(Invoice.id)).scalar() or 0
    return f"I2P-{year}-{count + 1:05d}"


def _activate_subscription_and_invoice(
    db: Session, payment: Payment, user: User
) -> tuple[Subscription, Invoice]:
    plan = db.get(Plan, payment.plan_id)
    now = datetime.now(UTC)
    existing_active = (
        db.query(Subscription)
        .filter(
            Subscription.user_id == user.id,
            Subscription.status.in_(("active", "trial")),
            Subscription.ends_at > now,
        )
        .order_by(Subscription.ends_at.desc())
        .first()
    )
    starts_at = existing_active.ends_at if existing_active else now
    ends_at = starts_at + timedelta(days=plan.billing_days)

    sub = Subscription(
        user_id=user.id,
        plan_id=plan.id,
        status="active",
        starts_at=now,
        ends_at=ends_at,
    )
    db.add(sub)
    db.flush()

    payment.subscription_id = sub.id
    payment.status = "paid"

    inv_no = _next_invoice_number(db)
    pdf_rel = generate_invoice_pdf(
        invoice_number=inv_no,
        user_name=user.full_name,
        user_email=user.email,
        plan_name=plan.name,
        amount_inr=payment.amount_inr,
        gst_inr=0,
        total_inr=payment.amount_inr,
        payment_mode=payment.mode,
        issued_at=now,
    )
    invoice = Invoice(
        invoice_number=inv_no,
        payment_id=payment.id,
        user_id=user.id,
        amount_inr=payment.amount_inr,
        gst_inr=0,
        total_inr=payment.amount_inr,
        pdf_path=pdf_rel,
    )
    db.add(invoice)

    send_notification(
        db,
        user=user,
        event_type="payment_confirmed",
        title=f"{plan.name} plan activated",
        body=f"Payment of Rs {payment.amount_inr} received. Invoice {inv_no} is ready. Active until {ends_at.strftime('%d %b %Y')}.",
        link_url="/billing",
    )
    return sub, invoice


@router.get("/subscription")
def get_my_subscription(
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    ensure_default_plans(db)
    now = datetime.now(UTC)
    sub = (
        db.query(Subscription)
        .filter(Subscription.user_id == user.id)
        .order_by(Subscription.ends_at.desc())
        .first()
    )
    if sub and sub.status == "active":
        end_dt = sub.ends_at if sub.ends_at.tzinfo else sub.ends_at.replace(tzinfo=UTC)
        if end_dt <= now:
            sub.status = "expired"
            db.commit()

    is_active = bool(
        sub
        and sub.status in ("active", "trial")
        and (sub.ends_at if sub.ends_at.tzinfo else sub.ends_at.replace(tzinfo=UTC)) > now
    )
    settings = get_settings()
    flags = get_setting(db, "feature_flags") or {}
    return {
        "has_active_subscription": is_active,
        "payment_mode": settings.payment_mode,
        "sandbox": True,
        "free_trial_enabled": bool(flags.get("free_trial_enabled", settings.enable_free_trial)),
        "subscription": (
            {
                "id": sub.id,
                "status": sub.status,
                "starts_at": sub.starts_at.isoformat(),
                "ends_at": sub.ends_at.isoformat(),
                "plan": serialize_plan(sub.plan),
            }
            if sub
            else None
        ),
    }


@router.post("/trial")
def start_free_trial(
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    flags = get_setting(db, "feature_flags") or {}
    if not flags.get("free_trial_enabled", False):
        raise AppError(
            code="TRIAL_DISABLED",
            message="Free trial is currently turned off.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    already = db.query(Subscription).filter(Subscription.user_id == user.id).first()
    if already:
        raise AppError(
            code="TRIAL_ALREADY_USED",
            message="Trial is only available for first-time founders.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    ensure_default_plans(db)
    basic = db.query(Plan).filter(Plan.code == "basic").first()
    now = datetime.now(UTC)
    days = int(flags.get("free_trial_days", 7))
    sub = Subscription(
        user_id=user.id,
        plan_id=basic.id,
        status="trial",
        starts_at=now,
        ends_at=now + timedelta(days=days),
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return {"subscription_id": sub.id, "ends_at": sub.ends_at.isoformat()}


@router.post("/checkout", status_code=status.HTTP_201_CREATED)
def create_checkout(
    payload: CheckoutRequest,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    ensure_default_plans(db)
    plan = db.get(Plan, payload.plan_id)
    if not plan or not plan.is_active:
        raise AppError(
            code="PLAN_NOT_FOUND",
            message="Selected plan is not available.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    idem = (payload.idempotency_key or f"chk-{user.id}-{plan.id}-{secrets.token_hex(8)}").strip()
    existing = db.query(Payment).filter(Payment.idempotency_key == idem).first()
    if existing:
        return {
            "payment_id": existing.id,
            "status": existing.status,
            "mode": existing.mode,
            "provider_order_id": existing.provider_order_id,
            "amount_inr": existing.amount_inr,
            "sandbox": True,
            "idempotent_replay": True,
        }

    order = create_payment_order(amount_inr=plan.price_inr, receipt=f"u{user.id}-p{plan.id}")
    payment = Payment(
        user_id=user.id,
        plan_id=plan.id,
        idempotency_key=idem,
        mode=order["mode"],
        provider_order_id=order["provider_order_id"],
        amount_inr=plan.price_inr,
        currency="INR",
        status="created",
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    return {
        "payment_id": payment.id,
        "status": payment.status,
        "mode": payment.mode,
        "provider_order_id": payment.provider_order_id,
        "razorpay_key_id": order.get("razorpay_key_id"),
        "amount_inr": payment.amount_inr,
        "amount_paise": order["amount_paise"],
        "currency": "INR",
        "sandbox": True,
    }


@router.post("/verify")
def verify_checkout_payment(
    payload: VerifyPaymentRequest,
    request: Request,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    # Row lock with SELECT FOR UPDATE for idempotent payment settlement
    payment = db.execute(
        select(Payment)
        .where(Payment.id == payload.payment_id, Payment.user_id == user.id)
        .with_for_update()
    ).scalar_one_or_none()

    if not payment:
        raise AppError(
            code="PAYMENT_NOT_FOUND",
            message="Payment record not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if payment.status == "paid":
        inv = db.query(Invoice).filter(Invoice.payment_id == payment.id).first()
        return {
            "paid": True,
            "payment_id": payment.id,
            "subscription_id": payment.subscription_id,
            "invoice_number": inv.invoice_number if inv else None,
            "sandbox": True,
            "idempotent_replay": True,
        }

    if payment.provider_order_id != payload.provider_order_id:
        raise AppError(
            code="ORDER_MISMATCH",
            message="Order reference mismatch.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    sig_ok = verify_payment_signature(
        mode=payment.mode,
        order_id=payload.provider_order_id,
        payment_id=payload.provider_payment_id,
        signature=payload.provider_signature,
    )
    if not sig_ok:
        payment.status = "failed"
        db.commit()
        raise AppError(
            code="INVALID_SIGNATURE",
            message="Payment signature verification failed.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    payment.provider_payment_id = payload.provider_payment_id
    payment.provider_signature = payload.provider_signature or "mock_verified"
    sub, invoice = _activate_subscription_and_invoice(db, payment, user)
    record_audit(
        db,
        user.id,
        "payment_verified",
        "payments",
        payment.id,
        {"mode": payment.mode, "amount_inr": payment.amount_inr, "invoice": invoice.invoice_number},
        ip_address=get_client_ip(request),
    )
    db.commit()

    return {
        "paid": True,
        "payment_id": payment.id,
        "subscription_id": sub.id,
        "invoice_id": invoice.id,
        "invoice_number": invoice.invoice_number,
        "ends_at": sub.ends_at.isoformat(),
        "sandbox": True,
    }


@router.post("/webhook/razorpay")
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    if not verify_razorpay_webhook_signature(raw_body, x_razorpay_signature or ""):
        raise AppError(
            code="INVALID_WEBHOOK_SIGNATURE",
            message="Invalid X-Razorpay-Signature header.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    event = json.loads(raw_body.decode("utf-8"))
    if event.get("event") == "payment.captured":
        entity = event.get("payload", {}).get("payment", {}).get("entity", {})
        order_id = entity.get("order_id")
        pay_id = entity.get("id")
        if order_id:
            payment = db.execute(
                select(Payment).where(Payment.provider_order_id == order_id).with_for_update()
            ).scalar_one_or_none()
            if payment and payment.status != "paid":
                user = db.get(User, payment.user_id)
                payment.provider_payment_id = pay_id
                _activate_subscription_and_invoice(db, payment, user)
                db.commit()
    return {"received": True}


@router.get("/history")
def list_my_payments(
    page: int = 1,
    page_size: int = 20,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    q = db.query(Payment).filter(Payment.user_id == user.id)
    total = q.count()
    items = (
        q.order_by(Payment.created_at.desc())
        .offset((max(1, page) - 1) * min(50, page_size))
        .limit(min(50, page_size))
        .all()
    )
    invs = {
        i.payment_id: i
        for i in db.query(Invoice).filter(Invoice.payment_id.in_([p.id for p in items])).all()
    }
    plans = {p.id: p.name for p in db.query(Plan).all()}
    return {
        "items": [
            {
                "id": p.id,
                "plan_name": plans.get(p.plan_id, "Plan"),
                "amount_inr": p.amount_inr,
                "mode": p.mode,
                "status": p.status,
                "provider_order_id": p.provider_order_id,
                "invoice_id": invs[p.id].id if p.id in invs else None,
                "invoice_number": invs[p.id].invoice_number if p.id in invs else None,
                "created_at": p.created_at.isoformat(),
                "sandbox": True,
            }
            for p in items
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/invoices/{invoice_id}/pdf")
def download_invoice_pdf(
    invoice_id: int,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    inv = db.get(Invoice, invoice_id)
    if not inv or inv.user_id != user.id:
        raise AppError(
            code="INVOICE_NOT_FOUND",
            message="Invoice not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if not inv.pdf_path:
        raise AppError(
            code="PDF_UNAVAILABLE",
            message="Invoice PDF is not available.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    path = resolve_stored_file(inv.pdf_path)
    return FileResponse(path, media_type="application/pdf", filename=f"{inv.invoice_number}.pdf")


@router.post("/{payment_id}/refund")
def refund_payment_admin(
    payment_id: int,
    payload: RefundRequest,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    payment = db.execute(
        select(Payment).where(Payment.id == payment_id).with_for_update()
    ).scalar_one_or_none()
    if not payment or payment.status != "paid":
        raise AppError(
            code="REFUND_INVALID",
            message="Only paid transactions can be refunded.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    payment.status = "refunded"
    payment.refunded_at = datetime.now(UTC)
    payment.refunded_by_id = admin.id
    payment.refund_reason = payload.reason
    if payment.subscription_id:
        sub = db.get(Subscription, payment.subscription_id)
        if sub:
            sub.status = "cancelled"
    record_audit(
        db,
        admin.id,
        "payment_refunded_mock",
        "payments",
        payment.id,
        {"reason": payload.reason, "amount_inr": payment.amount_inr},
    )
    db.commit()
    return {"refunded": True, "payment_id": payment.id, "sandbox": True}


def run_subscription_reminders(db: Session) -> dict:
    now = datetime.now(UTC)
    in_5_days = now + timedelta(days=5)
    sent_5d = 0
    sent_exp = 0

    subs = db.query(Subscription).filter(Subscription.status.in_(("active", "trial"))).all()
    for sub in subs:
        ends = sub.ends_at if sub.ends_at.tzinfo else sub.ends_at.replace(tzinfo=UTC)
        user = db.get(User, sub.user_id)
        if not user:
            continue
        if ends <= now:
            sub.status = "expired"
            if not sub.reminder_expiry_sent:
                sub.reminder_expiry_sent = True
                send_notification(
                    db,
                    user=user,
                    event_type="subscription_expired",
                    title="Your Idea2Proof plan has expired",
                    body="You can still view your data, but renewing your plan is required to publish ideas.",
                    link_url="/billing",
                )
                sent_exp += 1
        elif ends <= in_5_days and not sub.reminder_5d_sent:
            sub.reminder_5d_sent = True
            send_notification(
                db,
                user=user,
                event_type="subscription_expiring",
                title="Your plan expires in 5 days",
                body=f"Your subscription ends on {ends.strftime('%d %b %Y')}. Renew anytime to keep publishing ideas.",
                link_url="/billing",
            )
            sent_5d += 1
    db.commit()
    return {"sent_5d_reminders": sent_5d, "sent_expiry_reminders": sent_exp}
