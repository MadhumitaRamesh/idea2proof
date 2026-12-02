import logging

import httpx

from app.core.config import get_settings

logger = logging.getLogger("idea2proof.sms")


def send_sms_otp(phone: str, code: str, purpose: str) -> dict:
    settings = get_settings()
    if settings.sms_mode == "twilio_verify" and settings.twilio_account_sid:
        url = f"https://verify.twilio.com/v2/Services/{settings.twilio_verify_service_sid}/Verifications"
        try:
            res = httpx.post(
                url,
                auth=(settings.twilio_account_sid, settings.twilio_auth_token),
                data={"To": phone, "Channel": "sms"},
                timeout=8.0,
            )
            res.raise_for_status()
            return {"mode": "twilio_verify", "sent": True, "sandbox": False}
        except Exception as exc:
            logger.error("Twilio Verify failed: %s", exc)
            return {"mode": "twilio_verify", "sent": False, "sandbox": False}

    # Console mode (development only: never log OTP in production)
    if not settings.is_production:
        logger.info("[DEV PHONE OTP] purpose=%s code=%s", purpose, code)
    return {"mode": "console", "sent": True, "sandbox": True}
