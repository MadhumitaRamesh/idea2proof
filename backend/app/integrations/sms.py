import logging
import re
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger("idea2proof.sms")

INDIA_MOBILE_RE = re.compile(r"^\+91[6-9]\d{9}$")
E164_RE = re.compile(r"^\+[1-9]\d{7,14}$")


def normalize_indian_phone(raw: str) -> tuple[str | None, str | None]:
    """
    Normalize Indian phone numbers to E.164 (+91XXXXXXXXXX).
    Accepts 10-digit Indian mobiles, 0XXXXXXXXXX, 91XXXXXXXXXX, +91XXXXXXXXXX,
    and valid international E.164 numbers starting with '+'.
    """
    if not raw or not raw.strip():
        return None, "Phone number is required."
    cleaned = re.sub(r"[\s\-()]+", "", raw.strip())

    if cleaned.startswith("+"):
        if cleaned.startswith("+91"):
            if not INDIA_MOBILE_RE.match(cleaned):
                return (
                    None,
                    "Enter a valid 10-digit Indian mobile number starting with 6, 7, 8, or 9 (e.g. +919876543210).",
                )
            return cleaned, None
        if not E164_RE.match(cleaned):
            return None, "Enter a valid phone number in E.164 format (e.g. +919876543210)."
        return cleaned, None

    digits = re.sub(r"\D", "", cleaned)
    if len(digits) == 10 and digits[0] in "6789":
        return f"+91{digits}", None
    if len(digits) == 11 and digits.startswith("0") and digits[1] in "6789":
        return f"+91{digits[1:]}", None
    if len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
        return f"+{digits}", None

    return (
        None,
        "Invalid Indian mobile number. Use 10 digits or +91XXXXXXXXXX (starting with 6–9).",
    )


def _friendly_twilio_error(status_code: int, body: dict[str, Any]) -> str:
    code = body.get("code")
    msg = body.get("message") or f"HTTP {status_code}"
    if code == 21608 or "unverified" in str(msg).lower():
        return (
            "Twilio trial account can only send SMS to verified phone numbers. "
            "Verify this number in the Twilio Console or upgrade your Twilio account."
        )
    if code in (60200, 21211):
        return f"Invalid phone number rejected by Twilio: {msg}"
    if status_code == 401:
        return "Twilio authentication failed. Check TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN."
    return f"Twilio SMS error ({code or status_code}): {msg}"


def send_sms_otp(phone: str, code: str, purpose: str) -> dict[str, Any]:
    normalized, err = normalize_indian_phone(phone)
    if err or not normalized:
        return {
            "mode": get_settings().sms_mode,
            "sent": False,
            "sandbox": False,
            "sandbox_label": None,
            "provider_checks_code": False,
            "error": err or "Invalid phone number.",
        }

    settings = get_settings()

    if settings.sms_mode == "twilio_verify":
        if not (
            settings.twilio_account_sid
            and settings.twilio_auth_token
            and settings.twilio_verify_service_sid
        ):
            return {
                "mode": "twilio_verify",
                "sent": False,
                "sandbox": False,
                "sandbox_label": None,
                "provider_checks_code": True,
                "error": "Twilio Verify is enabled but TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, or TWILIO_VERIFY_SERVICE_SID is missing.",
            }
        url = f"https://verify.twilio.com/v2/Services/{settings.twilio_verify_service_sid}/Verifications"
        try:
            res = httpx.post(
                url,
                auth=(settings.twilio_account_sid, settings.twilio_auth_token),
                data={"To": normalized, "Channel": "sms"},
                timeout=10.0,
            )
            if res.status_code >= 400:
                body = res.json() if "json" in res.headers.get("content-type", "") else {}
                return {
                    "mode": "twilio_verify",
                    "sent": False,
                    "sandbox": False,
                    "sandbox_label": None,
                    "provider_checks_code": True,
                    "error": _friendly_twilio_error(res.status_code, body),
                }
            return {
                "mode": "twilio_verify",
                "sent": True,
                "sandbox": False,
                "sandbox_label": None,
                "provider_checks_code": True,
                "error": None,
            }
        except Exception as exc:
            logger.error("Twilio Verify request failed: %s", exc)
            return {
                "mode": "twilio_verify",
                "sent": False,
                "sandbox": False,
                "sandbox_label": None,
                "provider_checks_code": True,
                "error": f"Could not reach Twilio Verify API: {exc}",
            }

    if settings.sms_mode == "msg91":
        if not (settings.msg91_auth_key and settings.msg91_template_id):
            return {
                "mode": "msg91",
                "sent": False,
                "sandbox": False,
                "sandbox_label": None,
                "provider_checks_code": False,
                "error": "MSG91 is enabled but MSG91_AUTH_KEY or MSG91_TEMPLATE_ID is missing.",
            }
        mobile_no_plus = normalized.lstrip("+")
        try:
            res = httpx.post(
                "https://control.msg91.com/api/v5/otp",
                headers={
                    "authkey": settings.msg91_auth_key,
                    "content-type": "application/json",
                },
                params={
                    "template_id": settings.msg91_template_id,
                    "mobile": mobile_no_plus,
                    "otp": code,
                    "otp_expiry": 5,
                },
                json={"OTP": code},
                timeout=10.0,
            )
            body = res.json() if "json" in res.headers.get("content-type", "") else {}
            if res.status_code >= 400 or str(body.get("type", "")).lower() == "error":
                msg = body.get("message") or f"HTTP {res.status_code}"
                return {
                    "mode": "msg91",
                    "sent": False,
                    "sandbox": False,
                    "sandbox_label": None,
                    "provider_checks_code": False,
                    "error": f"MSG91 SMS error: {msg}",
                }
            return {
                "mode": "msg91",
                "sent": True,
                "sandbox": False,
                "sandbox_label": None,
                "provider_checks_code": False,
                "error": None,
            }
        except Exception as exc:
            logger.error("MSG91 request failed: %s", exc)
            return {
                "mode": "msg91",
                "sent": False,
                "sandbox": False,
                "sandbox_label": None,
                "provider_checks_code": False,
                "error": f"Could not reach MSG91 API: {exc}",
            }

    # Console mode (development only — NEVER log OTP in production or non-console modes)
    if not settings.is_production and settings.sms_mode == "console":
        logger.info("[DEV PHONE OTP] purpose=%s phone=%s code=%s", purpose, normalized, code)
        print(f"[DEV PHONE OTP] purpose={purpose} phone={normalized} code={code}", flush=True)
    return {
        "mode": "console",
        "sent": True,
        "sandbox": True,
        "sandbox_label": "Test mode: SMS logged to console",
        "provider_checks_code": False,
        "error": None,
    }


def check_twilio_verify_code(phone: str, code: str) -> tuple[bool, str | None]:
    """Ask Twilio Verify API to verify a 6-digit SMS code."""
    settings = get_settings()
    normalized, err = normalize_indian_phone(phone)
    if err or not normalized:
        return False, err or "Invalid phone number."
    url = f"https://verify.twilio.com/v2/Services/{settings.twilio_verify_service_sid}/VerificationCheck"
    try:
        res = httpx.post(
            url,
            auth=(settings.twilio_account_sid, settings.twilio_auth_token),
            data={"To": normalized, "Code": code.strip()},
            timeout=10.0,
        )
        body = res.json() if "json" in res.headers.get("content-type", "") else {}
        if res.status_code >= 400:
            return False, _friendly_twilio_error(res.status_code, body)
        if body.get("status") == "approved":
            return True, None
        return False, "Incorrect OTP code."
    except Exception as exc:
        logger.error("Twilio VerificationCheck failed: %s", exc)
        return False, f"Could not verify code with Twilio: {exc}"
