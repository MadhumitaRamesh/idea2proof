from datetime import UTC, datetime, timedelta

import pytest

from app.core.errors import AppError
from app.core.security import (
    compute_gstin_checksum,
    decrypt_field,
    encrypt_field,
    mask_pan,
    validate_gstin,
    validate_pan,
)
from app.db.models import OtpCode
from app.services.otp_service import issue_otp, verify_otp


def test_pan_validation_and_encryption():
    ok = validate_pan("ABCDE1234F", "Priya Sharma", "Priya Sharma")
    assert ok["valid"] is False  # 4th char 'D' is invalid holder type

    good = validate_pan("ABCPK1234F", "Priya Krishnan", "Priya Krishnan")
    assert good["valid"] is True
    assert good["holder_type"] == "P"
    assert mask_pan("ABCPK1234F") == "AB***1234*F"

    mismatch = validate_pan("ABCPK1234F", "Priya Krishnan", "Vikram Malhotra")
    assert mismatch["valid"] is False

    enc = encrypt_field("ABCPK1234F")
    assert "ABCPK1234F" not in enc
    assert decrypt_field(enc) == "ABCPK1234F"


def test_gstin_checksum_validation():
    base14 = "33ABCPK1234F1Z"
    chk = compute_gstin_checksum(base14)
    valid_gstin = base14 + chk

    ok, err = validate_gstin(valid_gstin, pan="ABCPK1234F")
    assert ok is True
    assert err is None

    # Wrong checksum
    bad_chk = "0" if chk != "0" else "1"
    ok2, err2 = validate_gstin(base14 + bad_chk)
    assert ok2 is False
    assert "checksum" in (err2 or "").lower()

    # PAN mismatch
    ok3, err3 = validate_gstin(valid_gstin, pan="XYZPK9999A")
    assert ok3 is False
    assert "pan" in (err3 or "").lower()


def test_otp_rules_attempts_cooldown_expiry_and_hourly_limit(db):
    res = issue_otp(
        db, user=None, channel="email", target="test@example.com", purpose="verify_email"
    )
    assert res["sent"] is True
    code = res["dev_otp"]
    assert len(code) == 6

    # Cooldown blocks immediate resend
    with pytest.raises(AppError) as exc_cd:
        issue_otp(db, user=None, channel="email", target="test@example.com", purpose="verify_email")
    assert exc_cd.value.code == "OTP_COOLDOWN"

    # Stored hashed, never plaintext
    row = db.query(OtpCode).first()
    assert row is not None
    assert row.code_hash != code

    # Wrong attempts up to max 5
    for _ in range(5):
        with pytest.raises(AppError) as exc_bad:
            verify_otp(
                db,
                channel="email",
                target="test@example.com",
                purpose="verify_email",
                code="000000" if code != "000000" else "999999",
            )
        assert exc_bad.value.code == "OTP_INVALID"

    with pytest.raises(AppError) as exc_max:
        verify_otp(
            db, channel="email", target="test@example.com", purpose="verify_email", code=code
        )
    assert exc_max.value.code == "OTP_MAX_ATTEMPTS"

    # Expiry check
    row.attempts = 0
    row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()
    with pytest.raises(AppError) as exc_exp:
        verify_otp(
            db, channel="email", target="test@example.com", purpose="verify_email", code=code
        )
    assert exc_exp.value.code == "OTP_EXPIRED"

    # Hourly send cap of 5
    for i in range(4):
        db.add(
            OtpCode(
                channel="email",
                target="test@example.com",
                purpose="verify_email",
                code_hash="x",
                expires_at=datetime.now(UTC) + timedelta(minutes=5),
                created_at=datetime.now(UTC) - timedelta(minutes=10 + i),
            )
        )
    # Age the original row past cooldown
    row.created_at = datetime.now(UTC) - timedelta(minutes=2)
    db.commit()
    with pytest.raises(AppError) as exc_hr:
        issue_otp(db, user=None, channel="email", target="test@example.com", purpose="verify_email")
    assert exc_hr.value.code == "OTP_HOURLY_LIMIT"
