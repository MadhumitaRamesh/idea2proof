import html
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

logger = logging.getLogger("idea2proof.email")


def build_otp_email_html(code: str, purpose_label: str, expiry_minutes: int = 5) -> str:
    safe_code = html.escape(code)
    safe_purpose = html.escape(purpose_label)
    return f"""<!doctype html>
<html lang="en">
  <body style="margin:0;padding:24px;background-color:#F6F2EC;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#1B1A17;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:540px;margin:0 auto;background:#FFFFFF;border:1px solid #E4DDD4;border-radius:20px;overflow:hidden;">
      <tr>
        <td style="padding:28px 32px;background:#1B1A17;color:#F6F2EC;">
          <div style="font-family:Georgia,serif;font-size:24px;letter-spacing:-0.01em;">Idea2<span style="font-style:italic;color:#C99272;">Proof</span></div>
          <div style="font-size:11px;letter-spacing:0.14em;text-transform:uppercase;color:#B8B0A6;margin-top:4px;">{safe_purpose}</div>
        </td>
      </tr>
      <tr>
        <td style="padding:32px;">
          <p style="margin:0 0 12px;font-size:15px;line-height:1.6;">Use the 6-digit verification code below to continue:</p>
          <div style="margin:20px 0;padding:18px 24px;background:#F6F2EC;border:1px solid #E4DDD4;border-radius:14px;text-align:center;font-size:32px;font-weight:700;letter-spacing:0.3em;color:#1B1A17;">
            {safe_code}
          </div>
          <p style="margin:0 0 12px;font-size:14px;color:#55504A;">This code expires in <strong>{expiry_minutes} minutes</strong> and can be tried up to 5 times.</p>
          <p style="margin:20px 0 0;font-size:12px;color:#55504A;border-top:1px solid #EFE9E1;padding-top:14px;">
            If you did not request this code, you can safely ignore this email.
          </p>
        </td>
      </tr>
    </table>
  </body>
</html>"""


def send_email(
    to_email: str,
    subject: str,
    body: str,
    *,
    html_body: str | None = None,
) -> dict:
    settings = get_settings()

    if settings.env == "test":
        return {
            "mode": "test_mock",
            "sent": True,
            "sandbox": True,
            "sandbox_label": "Test mode: email caught locally",
            "error": None,
        }

    is_real = settings.is_real_smtp_configured
    if settings.email_mode == "console" and not is_real:
        if not settings.is_production:
            logger.info("[EMAIL LOCAL] to=%s subject=%s", to_email, subject)
            print(f"[EMAIL LOCAL] to={to_email} subject={subject}\n{body}", flush=True)
        return {
            "mode": "console",
            "sent": True,
            "sandbox": True,
            "sandbox_label": "Test mode: email caught locally",
            "error": None,
        }

    # Default to local Mailpit when SMTP_HOST is empty in non-production
    smtp_host = (settings.smtp_host or "").strip() or "localhost"
    smtp_port = settings.smtp_port or (587 if is_real else 1025)
    is_local_mailpit = smtp_host.lower() in ("localhost", "127.0.0.1", "mailpit")

    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as smtp:
            smtp.ehlo()
            if settings.smtp_starttls:
                smtp.starttls()
                smtp.ehlo()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(msg)
        return {
            "mode": "smtp_mailpit" if is_local_mailpit else "smtp",
            "sent": True,
            "sandbox": is_local_mailpit,
            "sandbox_label": "Test mode: email caught locally" if is_local_mailpit else None,
            "error": None,
        }
    except Exception as exc:
        err_msg = f"SMTP delivery failed ({smtp_host}:{smtp_port}): {exc}"
        logger.error("Email send error to=%s: %s", to_email, err_msg)
        if is_local_mailpit and not settings.is_production:
            # Mailpit not running locally -> catch in dev server console with clear test-mode label
            logger.info("[EMAIL LOCAL FALLBACK] to=%s subject=%s\n%s", to_email, subject, body)
            print(f"[EMAIL LOCAL FALLBACK] to={to_email} subject={subject}\n{body}", flush=True)
            return {
                "mode": "console_fallback",
                "sent": True,
                "sandbox": True,
                "sandbox_label": "Test mode: email caught locally",
                "error": None,
            }
        # Never fake a success when a real SMTP server is configured!
        return {
            "mode": "smtp",
            "sent": False,
            "sandbox": False,
            "sandbox_label": None,
            "error": err_msg,
        }
