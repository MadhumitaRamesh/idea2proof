import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.models import FraudFlag, Response, User

SPAM_PATTERNS = [
    re.compile(r"https?://", re.IGNORECASE),
    re.compile(r"(.)\1{5,}"),
    re.compile(r"\b(buy now|click here|free money|whatsapp me|telegram)\b", re.IGNORECASE),
]


def is_spam_comment(comment: str | None) -> bool:
    if not comment or not comment.strip():
        return False
    text = comment.strip()
    for pat in SPAM_PATTERNS:
        if pat.search(text):
            return True
    words = [w.lower() for w in re.findall(r"[a-zA-Z0-9]+", text)]
    if len(words) >= 6 and len(set(words)) <= 2:
        return True
    return False


def compute_voter_trust_weight(db: Session, user: User, *, is_flagged: bool) -> float:
    if is_flagged or user.is_frozen:
        return 0.0
    open_user_flags = (
        db.query(func.count(FraudFlag.id))
        .filter(FraudFlag.user_id == user.id, FraudFlag.status == "open")
        .scalar()
        or 0
    )
    if open_user_flags > 0:
        return 0.0

    # History of quality non-flagged, non-spam responses with >= 15 words
    past = (
        db.query(Response)
        .filter(
            Response.user_id == user.id,
            Response.is_flagged.is_(False),
            Response.is_spam.is_(False),
            Response.comment.isnot(None),
        )
        .all()
    )
    quality_count = sum(1 for r in past if len((r.comment or "").split()) >= 15)
    bonus = min(0.5, quality_count * 0.05)
    return round(min(1.5, 1.0 + bonus), 2)


def evaluate_response_fraud(
    db: Session,
    *,
    user: User,
    idea_id: int,
    device_id: str | None,
    ip_hash: str | None,
) -> tuple[bool, list[tuple[str, str]]]:
    reasons: list[tuple[str, str]] = []
    now = datetime.now(UTC)
    ten_min_ago = now - timedelta(minutes=10)

    # 1. Existing open fraud flag on user (e.g. multi-account device)
    open_flag = (
        db.query(FraudFlag).filter(FraudFlag.user_id == user.id, FraudFlag.status == "open").first()
    )
    if open_flag:
        reasons.append(
            ("open_account_flag", f"User has an unresolved fraud flag ({open_flag.reason_code}).")
        )

    # 2. >5 responses from one device in 10 minutes
    if device_id:
        dev_count = (
            db.query(func.count(Response.id))
            .filter(Response.device_id == device_id, Response.created_at >= ten_min_ago)
            .scalar()
            or 0
        )
        if dev_count >= 5:
            reasons.append(
                (
                    "device_velocity",
                    f"More than 5 responses from device in 10 minutes ({dev_count + 1}).",
                )
            )

    # 3. >5 responses from one network IP hash in 10 minutes
    if ip_hash:
        ip_count = (
            db.query(func.count(Response.id))
            .filter(Response.ip_hash == ip_hash, Response.created_at >= ten_min_ago)
            .scalar()
            or 0
        )
        if ip_count >= 5:
            reasons.append(
                (
                    "network_velocity",
                    f"More than 5 responses from network in 10 minutes ({ip_count + 1}).",
                )
            )

    # 4. Unusual burst on same idea (>10 responses from same network/device in 5 min)
    five_min_ago = now - timedelta(minutes=5)
    if ip_hash:
        burst_count = (
            db.query(func.count(Response.id))
            .filter(
                Response.idea_id == idea_id,
                Response.ip_hash == ip_hash,
                Response.created_at >= five_min_ago,
            )
            .scalar()
            or 0
        )
        if burst_count >= 4:
            reasons.append(("idea_burst", f"Unusual response burst detected for idea #{idea_id}."))

    return len(reasons) > 0, reasons
