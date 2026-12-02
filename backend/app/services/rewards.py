import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.models import (
    Badge,
    FounderOfferCode,
    Idea,
    Perk,
    Pledge,
    Referral,
    Response,
    RewardLedger,
    User,
    UserBadge,
)
from app.services.settings_service import get_setting

DEFAULT_BADGES = [
    ("first_vote", "First Proof", "Submitted your first verified product evaluation.", "sparkles"),
    ("early_backer", "Early Backer", "Made your first non-binding promise to buy.", "heart"),
    (
        "helpful_critic",
        "Helpful Critic",
        "Wrote 5 quality comments with 15+ words.",
        "message-square",
    ),
    (
        "connector",
        "Community Connector",
        "Brought 3 verified responses via referral links.",
        "share-2",
    ),
    (
        "pioneer_25",
        "Validation Pioneer",
        "Completed 25 quality responses — certificate unlocked!",
        "award",
    ),
]

DEFAULT_PERKS = [
    (
        "Insider Tasting Pass",
        "Priority invitation to local founder tasting pop-ups in partner cities.",
        150,
        50,
    ),
    (
        "Idea2Proof Supporter Badge",
        "Highlight your profile with a verified top-reviewer badge on comments.",
        100,
        200,
    ),
    (
        "Founder AMA Seat",
        "Access to monthly live Q&A sessions with Indian D2C founders.",
        250,
        40,
    ),
    (
        "Community Merch Voucher",
        "Redeemable code for Idea2Proof eco tote or notebook (sandbox perk).",
        400,
        25,
    ),
]


def ensure_default_badges_and_perks(db: Session) -> None:
    existing_b = {b.code for b in db.query(Badge).all()}
    changed = False
    for code, name, desc, icon in DEFAULT_BADGES:
        if code not in existing_b:
            db.add(Badge(code=code, name=name, description=desc, icon=icon, criteria_json={}))
            changed = True
    if db.query(Perk).count() == 0:
        for title, desc, cost, stock in DEFAULT_PERKS:
            db.add(
                Perk(title=title, description=desc, points_cost=cost, stock=stock, is_active=True)
            )
            changed = True
    if changed:
        db.commit()


def get_user_points_balance(db: Session, user_id: int) -> int:
    return int(
        db.query(func.coalesce(func.sum(RewardLedger.points), 0))
        .filter(RewardLedger.user_id == user_id)
        .scalar()
        or 0
    )


def get_user_lifetime_points(db: Session, user_id: int) -> int:
    return int(
        db.query(func.coalesce(func.sum(RewardLedger.points), 0))
        .filter(RewardLedger.user_id == user_id, RewardLedger.points > 0)
        .scalar()
        or 0
    )


def get_level_info(db: Session, lifetime_points: int) -> dict:
    rules = get_setting(db, "reward_rules") or {}
    levels = rules.get(
        "levels",
        [
            {"name": "Taster", "min_points": 0},
            {"name": "Insider", "min_points": 200},
            {"name": "Trendsetter", "min_points": 1000},
        ],
    )
    sorted_levels = sorted(levels, key=lambda x: x["min_points"])
    current = sorted_levels[0]
    next_level = None
    for idx, lvl in enumerate(sorted_levels):
        if lifetime_points >= lvl["min_points"]:
            current = lvl
            next_level = sorted_levels[idx + 1] if idx + 1 < len(sorted_levels) else None
    return {
        "name": current["name"],
        "min_points": current["min_points"],
        "next_level": next_level["name"] if next_level else None,
        "points_to_next": max(0, next_level["min_points"] - lifetime_points) if next_level else 0,
    }


def award_points(
    db: Session,
    *,
    user_id: int,
    event_type: str,
    points: int,
    reference_type: str | None = None,
    reference_id: int | None = None,
    note: str | None = None,
    respect_daily_cap: bool = True,
) -> int:
    if points <= 0:
        return 0
    rules = get_setting(db, "reward_rules") or {}
    daily_cap = int(rules.get("daily_points_cap", 100))

    awarded = points
    if respect_daily_cap:
        since = datetime.now(UTC) - timedelta(hours=24)
        earned_today = int(
            db.query(func.coalesce(func.sum(RewardLedger.points), 0))
            .filter(
                RewardLedger.user_id == user_id,
                RewardLedger.points > 0,
                RewardLedger.created_at >= since,
            )
            .scalar()
            or 0
        )
        remaining = max(0, daily_cap - earned_today)
        awarded = min(points, remaining)
        if awarded <= 0:
            return 0

    db.add(
        RewardLedger(
            user_id=user_id,
            event_type=event_type,
            points=awarded,
            reference_type=reference_type,
            reference_id=reference_id,
            note=note,
        )
    )
    return awarded


def check_and_award_badges(db: Session, user_id: int) -> list[str]:
    ensure_default_badges_and_perks(db)
    existing_ids = {
        ub.badge_id for ub in db.query(UserBadge).filter(UserBadge.user_id == user_id).all()
    }
    badges_by_code = {b.code: b for b in db.query(Badge).all()}

    responses = (
        db.query(Response).filter(Response.user_id == user_id, Response.is_flagged.is_(False)).all()
    )
    quality_responses = sum(
        1 for r in responses if not r.is_spam and len((r.comment or "").split()) >= 15
    )
    pledge_count = db.query(Pledge).filter(Pledge.user_id == user_id).count()
    ref_verified = int(
        db.query(func.coalesce(func.sum(Referral.verified_responses), 0))
        .filter(Referral.referrer_id == user_id)
        .scalar()
        or 0
    )

    earned_codes: list[str] = []
    checks = [
        ("first_vote", len(responses) >= 1),
        ("early_backer", pledge_count >= 1),
        ("helpful_critic", quality_responses >= 5),
        ("connector", ref_verified >= 3),
        ("pioneer_25", quality_responses >= 25),
    ]
    for code, ok in checks:
        b = badges_by_code.get(code)
        if ok and b and b.id not in existing_ids:
            db.add(UserBadge(user_id=user_id, badge_id=b.id))
            earned_codes.append(code)
    return earned_codes


def award_spotted_early_for_go_idea(db: Session, idea_id: int) -> int:
    rules = get_setting(db, "reward_rules") or {}
    bonus = int(rules.get("spotted_early_points", 50))
    pledges = (
        db.query(Pledge)
        .filter(
            Pledge.idea_id == idea_id,
            Pledge.status.in_(("pledged", "charge_pending", "charged_test")),
        )
        .all()
    )
    awarded_users = 0
    for pl in pledges:
        already = (
            db.query(RewardLedger)
            .filter(
                RewardLedger.user_id == pl.user_id,
                RewardLedger.event_type == "spotted_early",
                RewardLedger.reference_type == "idea",
                RewardLedger.reference_id == idea_id,
            )
            .first()
        )
        if not already:
            award_points(
                db,
                user_id=pl.user_id,
                event_type="spotted_early",
                points=bonus,
                reference_type="idea",
                reference_id=idea_id,
                note=f"Spotted Early bonus for idea #{idea_id} reaching a Go verdict!",
                respect_daily_cap=False,
            )
            awarded_users += 1
    return awarded_users


def issue_founder_offer_codes(db: Session, idea: Idea) -> int:
    if not idea.test_plan or not idea.test_plan.reward_offer_title:
        return 0
    top_n = idea.test_plan.reward_top_n
    responders = (
        db.query(Response.user_id)
        .filter(Response.idea_id == idea.id, Response.is_flagged.is_(False))
        .distinct()
        .all()
    )
    user_ids = [r[0] for r in responders]
    if not user_ids:
        return 0

    ranked = sorted(user_ids, key=lambda uid: get_user_lifetime_points(db, uid), reverse=True)[
        :top_n
    ]
    issued = 0
    for rank_idx, uid in enumerate(ranked, start=1):
        exists = (
            db.query(FounderOfferCode)
            .filter(FounderOfferCode.idea_id == idea.id, FounderOfferCode.user_id == uid)
            .first()
        )
        if not exists:
            code = f"I2P-{idea.id}-{secrets.token_hex(3).upper()}"
            db.add(
                FounderOfferCode(
                    idea_id=idea.id,
                    user_id=uid,
                    rank_position=rank_idx,
                    code=code,
                    offer_title=idea.test_plan.reward_offer_title,
                )
            )
            issued += 1
    return issued


def count_quality_responses(db: Session, user_id: int) -> int:
    rows = (
        db.query(Response)
        .filter(
            Response.user_id == user_id,
            Response.is_flagged.is_(False),
            Response.is_spam.is_(False),
            Response.comment.isnot(None),
        )
        .all()
    )
    return sum(1 for r in rows if len((r.comment or "").split()) >= 15)


def get_user_profile_summary(db: Session, user: User) -> dict:
    balance = get_user_points_balance(db, user.id)
    lifetime = get_user_lifetime_points(db, user.id)
    level = get_level_info(db, lifetime)
    quality = count_quality_responses(db, user.id)
    return {
        "points_balance": balance,
        "lifetime_points": lifetime,
        "level": level,
        "quality_responses": quality,
        "certificate_eligible": quality >= 25,
    }
