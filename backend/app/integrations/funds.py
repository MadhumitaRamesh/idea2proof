import secrets
from decimal import Decimal
from typing import Any

import httpx

from app.core.config import get_settings


def execute_funds_check(
    *,
    mode: str,
    declared_amount_inr: float | None = None,
    consent_id: str | None = None,
) -> dict[str, Any]:
    """
    Never stores raw bank transactions or account numbers.
    Returns only the computed available amount, mode, consent_id, and UI label.
    """
    settings = get_settings()

    if mode == "aa_provider" and settings.aa_provider_base_url:
        try:
            res = httpx.post(
                f"{settings.aa_provider_base_url.rstrip('/')}/consent/balance-summary",
                headers={"Authorization": f"Bearer {settings.aa_provider_api_key}"},
                json={"consent_id": consent_id},
                timeout=10.0,
            )
            res.raise_for_status()
            data = res.json()
            return {
                "mode": "aa_provider",
                "available_amount_inr": Decimal(str(data.get("available_amount_inr", 0))),
                "consent_id": data.get("consent_id") or consent_id,
                "label": "Account Aggregator verified",
                "sandbox": False,
            }
        except Exception:
            # Safe fallback to aa_mock if provider is not reachable
            mode = "aa_mock"

    if mode == "aa_mock":
        cid = consent_id or f"AA-MOCK-{secrets.token_hex(6).upper()}"
        amount = Decimal(str(declared_amount_inr if declared_amount_inr is not None else 125000))
        return {
            "mode": "aa_mock",
            "available_amount_inr": amount,
            "consent_id": cid,
            "label": "Account Aggregator (Sandbox)",
            "sandbox": True,
        }

    # Default self_declared mode
    amount = Decimal(str(max(0.0, float(declared_amount_inr or 0.0))))
    return {
        "mode": "self_declared",
        "available_amount_inr": amount,
        "consent_id": None,
        "label": "Self declared",
        "sandbox": False,
    }
