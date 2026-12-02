import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

logger = logging.getLogger("idea2proof.email")


def send_email(to_email: str, subject: str, body: str) -> dict:
    settings = get_settings()
    if settings.email_mode == "console" or settings.env == "test":
        if settings.env != "production":
            logger.info("[EMAIL CONSOLE] to=%s subject=%s", to_email, subject)
        return {"mode": "console", "sent": True, "sandbox": True}

    msg = EmailMessage()
    msg["From"] = settings.email_from
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=5) as smtp:
            if settings.smtp_use_tls:
                smtp.starttls()
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(msg)
        return {
            "mode": "smtp",
            "sent": True,
            "sandbox": settings.smtp_host in ("localhost", "mailpit"),
        }
    except Exception as exc:
        logger.warning("SMTP send failed (%s); falling back to console log in non-prod", exc)
        if not settings.is_production:
            return {"mode": "console_fallback", "sent": True, "sandbox": True}
        return {"mode": "smtp", "sent": False, "sandbox": False}
