from unittest.mock import MagicMock, patch

import pytest

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.integrations.email import build_otp_email_html, send_email
from app.integrations.sms import normalize_indian_phone
from app.services.otp_service import issue_otp, mask_contact, verify_otp


def test_indian_phone_normalization():
    assert normalize_indian_phone("9876543210") == ("+919876543210", None)
    assert normalize_indian_phone("09876543210") == ("+919876543210", None)
    assert normalize_indian_phone("91 98765-43210") == ("+919876543210", None)
    assert normalize_indian_phone("+919876543210") == ("+919876543210", None)

    norm, err = normalize_indian_phone("1234567890")
    assert norm is None and err is not None

    norm2, err2 = normalize_indian_phone("abc")
    assert norm2 is None and err2 is not None


def test_mask_contact():
    assert mask_contact("email", "priya@brand.in") == "pr***@brand.in"
    assert mask_contact("phone", "+919876543210") == "+91*****210"


def test_html_otp_email_contains_code_expiry_and_ignore_notice():
    html = build_otp_email_html("654321", "Email Verification", 5)
    assert "654321" in html
    assert "5 minutes" in html
    assert "ignore this email" in html.lower()


def test_real_smtp_delivery_and_failure_not_faked(monkeypatch):
    fake_settings = Settings(
        _env_file=None,
        env="development",
        email_mode="smtp",
        smtp_host="smtp.gmail.com",
        smtp_port=587,
        smtp_user="sender@gmail.com",
        smtp_password="app-password",
        smtp_from="sender@gmail.com",
        smtp_starttls=True,
    )
    monkeypatch.setattr("app.integrations.email.get_settings", lambda: fake_settings)

    mock_smtp = MagicMock()
    mock_ctx = MagicMock()
    mock_ctx.__enter__.return_value = mock_smtp
    with patch("app.integrations.email.smtplib.SMTP", return_value=mock_ctx) as smtp_cls:
        res = send_email(
            "user@example.com",
            "OTP",
            "Code 123456",
            html_body=build_otp_email_html("123456", "Verify", 5),
        )
        assert res["sent"] is True
        assert res["sandbox"] is False
        assert res["mode"] == "smtp"
        smtp_cls.assert_called_once_with("smtp.gmail.com", 587, timeout=10)
        mock_smtp.starttls.assert_called_once()
        mock_smtp.login.assert_called_once_with("sender@gmail.com", "app-password")
        mock_smtp.send_message.assert_called_once()

    # On failure, real SMTP MUST return sent=False (never fake success)
    with patch("app.integrations.email.smtplib.SMTP", side_effect=OSError("Connection refused")):
        fail_res = send_email("user@example.com", "OTP", "Code 123456")
        assert fail_res["sent"] is False
        assert "Connection refused" in (fail_res["error"] or "")


def test_twilio_verify_send_trial_error_and_check(db, monkeypatch):
    fake_settings = Settings(
        env="development",
        sms_mode="twilio_verify",
        twilio_account_sid="AC123",
        twilio_auth_token="secret",
        twilio_verify_service_sid="VA456",
    )
    monkeypatch.setattr("app.integrations.sms.get_settings", lambda: fake_settings)
    monkeypatch.setattr("app.services.otp_service.get_settings", lambda: fake_settings)

    # Trial unverified number error 21608 -> clear message
    err_resp = MagicMock(
        status_code=400,
        headers={"content-type": "application/json"},
    )
    err_resp.json.return_value = {"code": 21608, "message": "Unverified number"}
    with patch("app.integrations.sms.httpx.post", return_value=err_resp):
        with pytest.raises(AppError) as exc:
            issue_otp(db, user=None, channel="phone", target="9876543210", purpose="verify_phone")
        assert exc.value.code == "OTP_DELIVERY_FAILED"
        assert "trial" in exc.value.message.lower()

    # Successful send + VerificationCheck
    ok_send = MagicMock(status_code=201, headers={"content-type": "application/json"})
    ok_send.json.return_value = {"status": "pending"}
    with patch("app.integrations.sms.httpx.post", return_value=ok_send):
        sent = issue_otp(
            db, user=None, channel="phone", target="9876543210", purpose="verify_phone"
        )
        assert sent["sent"] is True
        assert sent["mode"] == "twilio_verify"
        assert sent["sandbox"] is False
        assert "dev_otp" not in sent  # NEVER leak dev_otp in real mode

    ok_check = MagicMock(status_code=200, headers={"content-type": "application/json"})
    ok_check.json.return_value = {"status": "approved"}
    with patch("app.integrations.sms.httpx.post", return_value=ok_check):
        rec = verify_otp(
            db, channel="phone", target="+919876543210", purpose="verify_phone", code="777888"
        )
        assert rec.consumed_at is not None


def test_msg91_send_and_local_hashed_verify(db, monkeypatch):
    fake_settings = Settings(
        env="development",
        sms_mode="msg91",
        msg91_auth_key="msg91-key",
        msg91_template_id="tpl-dlt-001",
    )
    monkeypatch.setattr("app.integrations.sms.get_settings", lambda: fake_settings)
    monkeypatch.setattr("app.services.otp_service.get_settings", lambda: fake_settings)

    captured_otp = {}

    def fake_post(url, **kwargs):
        captured_otp["code"] = kwargs["params"]["otp"]
        captured_otp["mobile"] = kwargs["params"]["mobile"]
        resp = MagicMock(status_code=200, headers={"content-type": "application/json"})
        resp.json.return_value = {"type": "success", "request_id": "req-1"}
        return resp

    with patch("app.integrations.sms.httpx.post", side_effect=fake_post):
        out = issue_otp(db, user=None, channel="phone", target="9876500001", purpose="verify_phone")
        assert out["sent"] is True
        assert out["mode"] == "msg91"
        assert out["sandbox"] is False
        assert "dev_otp" not in out
        assert captured_otp["mobile"] == "919876500001"

    # Verified locally against our hashed otp_codes table
    rec = verify_otp(
        db,
        channel="phone",
        target="+919876500001",
        purpose="verify_phone",
        code=captured_otp["code"],
    )
    assert rec.consumed_at is not None


def test_startup_warnings_detect_missing_provider_keys():
    s = Settings(
        _env_file=None,
        env="development",
        email_mode="smtp",
        smtp_host="smtp.gmail.com",
        smtp_user="",
        smtp_password="",
        sms_mode="twilio_verify",
        twilio_account_sid="",
        twilio_auth_token="",
        twilio_verify_service_sid="",
    )
    warns = s.get_startup_warnings()
    assert len(warns) >= 2
    assert any("SMTP_USER" in w for w in warns)
    assert any("TWILIO_ACCOUNT_SID" in w for w in warns)
    assert get_settings() is not None
