import base64
import hashlib
import hmac
import re
import secrets
from datetime import UTC, datetime, timedelta
from difflib import SequenceMatcher
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from cryptography.fernet import Fernet

from app.core.config import get_settings

ph = PasswordHasher()

PAN_REGEX = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
PAN_VALID_HOLDER_TYPES = {"P", "C", "H", "F", "A", "T", "B", "L", "J", "G"}
GSTIN_REGEX = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
GSTIN_CHARSET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def hash_password(password: str) -> str:
    return ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return ph.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def check_password_strength(password: str) -> tuple[bool, str | None]:
    if len(password) < 10:
        return False, "Password must be at least 10 characters long."
    if not any(c.isupper() for c in password):
        return False, "Password must include at least one uppercase letter."
    if not any(c.islower() for c in password):
        return False, "Password must include at least one lowercase letter."
    if not any(c.isdigit() for c in password):
        return False, "Password must include at least one number."
    return True, None


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def generate_otp_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(code: str, target: str) -> str:
    settings = get_settings()
    msg = f"{target.strip().lower()}:{code}".encode()
    return hmac.new(settings.jwt_secret_key.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def verify_otp_hash(code: str, target: str, expected_hash: str) -> bool:
    computed = hash_otp(code, target)
    return hmac.compare_digest(computed, expected_hash)


def _get_fernet() -> Fernet:
    settings = get_settings()
    raw = settings.field_encryption_key.encode("utf-8")
    try:
        return Fernet(raw)
    except Exception:
        derived = base64.urlsafe_b64encode(hashlib.sha256(raw).digest())
        return Fernet(derived)


def encrypt_field(plaintext: str) -> str:
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_field(ciphertext: str) -> str:
    return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")


def mask_pan(pan: str) -> str:
    clean = pan.strip().upper()
    if len(clean) != 10:
        return "**********"
    return f"{clean[:2]}***{clean[5:9]}*{clean[9]}"


def validate_pan(pan: str, profile_name: str, name_on_pan: str | None = None) -> dict[str, Any]:
    clean = pan.strip().upper()
    if not PAN_REGEX.match(clean):
        return {
            "valid": False,
            "error": "PAN must match the 10-character format AAAAA9999A.",
        }
    holder_type = clean[3]
    if holder_type not in PAN_VALID_HOLDER_TYPES:
        return {
            "valid": False,
            "error": f"Invalid PAN holder type '{holder_type}' at 4th character.",
        }
    target_name = (name_on_pan or profile_name).strip()
    ratio = SequenceMatcher(None, profile_name.strip().lower(), target_name.lower()).ratio()
    # Also check token overlap for Indian names (e.g. "Ramesh K" vs "Ramesh Kumar")
    p_tokens = set(profile_name.strip().lower().split())
    n_tokens = set(target_name.lower().split())
    token_score = len(p_tokens & n_tokens) / max(1, min(len(p_tokens), len(n_tokens)))
    match_score = round(max(ratio, token_score) * 100.0, 2)
    if match_score < 50.0:
        return {
            "valid": False,
            "error": "Name on PAN does not sufficiently match your profile name.",
            "name_match_score": match_score,
        }
    return {
        "valid": True,
        "pan": clean,
        "masked": mask_pan(clean),
        "holder_type": holder_type,
        "name_match_score": match_score,
    }


def compute_gstin_checksum(first_14: str) -> str:
    total = 0
    for idx, ch in enumerate(first_14):
        code_point = GSTIN_CHARSET.index(ch)
        factor = 1 if idx % 2 == 0 else 2
        product = code_point * factor
        quotient = product // 36
        remainder = product % 36
        total += quotient + remainder
    check_code_point = (36 - (total % 36)) % 36
    return GSTIN_CHARSET[check_code_point]


def validate_gstin(gstin: str, pan: str | None = None) -> tuple[bool, str | None]:
    clean = gstin.strip().upper()
    if not GSTIN_REGEX.match(clean):
        return False, "GSTIN must be a valid 15-character Indian GST number."
    state_code = int(clean[:2])
    if state_code < 1 or state_code > 38:
        return False, "GSTIN state code must be between 01 and 38."
    expected_check = compute_gstin_checksum(clean[:14])
    if clean[14] != expected_check:
        return False, "GSTIN checksum digit is invalid."
    if pan and clean[2:12] != pan.strip().upper():
        return False, "GSTIN embedded PAN does not match your PAN."
    return True, None


def create_access_token(user_id: int, role: str) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.access_token_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])


def create_admin_challenge_token(user_id: int, email: str) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "email": email,
        "type": "admin_otp_challenge",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=6)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_admin_challenge_token(token: str) -> dict[str, Any]:
    payload = decode_access_token(token)
    if payload.get("type") != "admin_otp_challenge":
        raise jwt.InvalidTokenError("Not an admin challenge token")
    return payload


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)
