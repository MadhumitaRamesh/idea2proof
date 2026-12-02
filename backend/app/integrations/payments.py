import hashlib
import hmac
import secrets
from typing import Any

import httpx

from app.core.config import get_settings


def create_payment_order(*, amount_inr: int, receipt: str) -> dict[str, Any]:
    settings = get_settings()
    if (
        settings.payment_mode == "razorpay_test"
        and settings.razorpay_key_id
        and settings.razorpay_key_secret
    ):
        res = httpx.post(
            "https://api.razorpay.com/v1/orders",
            auth=(settings.razorpay_key_id, settings.razorpay_key_secret),
            json={
                "amount": amount_inr * 100,
                "currency": "INR",
                "receipt": receipt[:40],
                "payment_capture": 1,
            },
            timeout=10.0,
        )
        res.raise_for_status()
        payload = res.json()
        return {
            "mode": "razorpay_test",
            "provider_order_id": payload["id"],
            "razorpay_key_id": settings.razorpay_key_id,
            "amount_paise": amount_inr * 100,
            "currency": "INR",
            "sandbox": True,
        }

    # Default mock sandbox mode
    order_id = f"order_mock_{secrets.token_hex(8)}"
    return {
        "mode": "mock",
        "provider_order_id": order_id,
        "razorpay_key_id": None,
        "amount_paise": amount_inr * 100,
        "currency": "INR",
        "sandbox": True,
    }


def compute_razorpay_signature(order_id: str, payment_id: str, secret: str) -> str:
    msg = f"{order_id}|{payment_id}".encode()
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def verify_payment_signature(*, mode: str, order_id: str, payment_id: str, signature: str) -> bool:
    settings = get_settings()
    if mode == "mock":
        return bool(order_id and payment_id)
    if not settings.razorpay_key_secret:
        return False
    expected = compute_razorpay_signature(order_id, payment_id, settings.razorpay_key_secret)
    return hmac.compare_digest(expected, signature)


def verify_razorpay_webhook_signature(raw_body: bytes, header_signature: str) -> bool:
    settings = get_settings()
    secret = settings.razorpay_webhook_secret or settings.razorpay_key_secret
    if not secret or not header_signature:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header_signature)
