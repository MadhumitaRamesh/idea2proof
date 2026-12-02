import re
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import status
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.models import Category, Idea, Subscription, User

DEFAULT_CATEGORIES = [
    (
        "food-and-beverage",
        "Food & Beverage",
        "Packaged foods, drinks, snacks, spices, condiments.",
        1,
    ),
    ("bakery", "Bakery & Confectionery", "Artisanal bakes, millet cookies, sweets, chocolates.", 2),
    (
        "cosmetics",
        "Cosmetics & Personal Care",
        "Skincare, haircare, soaps, herbal beauty products.",
        3,
    ),
    ("handmade-and-craft", "Handmade & Craft", "Pottery, handloom, decor, artisanal gifts.", 4),
    ("apparel", "Apparel & Accessories", "Clothing, sustainable textiles, footwear, bags.", 5),
    ("electronics", "Consumer Electronics", "Smart gadgets, kitchen appliances, hardware.", 6),
    ("other", "Other Consumer Products", "Home goods, stationery, pet care, lifestyle.", 7),
]

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"submitted", "archived"},
    "changes_requested": {"submitted", "archived"},
    "submitted": {"live", "changes_requested", "rejected"},
    "rejected": {"draft", "archived"},
    "live": {"closed", "archived"},
    "closed": {"verdict_ready", "archived"},
    "verdict_ready": {"compliance", "archived"},
    "compliance": {"documents_review", "archived"},
    "documents_review": {"funds_check", "archived"},
    "funds_check": {"funding", "archived"},
    "funding": {"launched", "archived"},
    "launched": {"archived"},
    "archived": set(),
}

ACTIVE_IDEA_STATES = {
    "submitted",
    "live",
    "closed",
    "verdict_ready",
    "compliance",
    "documents_review",
    "funds_check",
    "funding",
}


def ensure_default_categories(db: Session) -> None:
    existing = {c.slug for c in db.query(Category).all()}
    changed = False
    for slug, name, desc, order in DEFAULT_CATEGORIES:
        if slug not in existing:
            db.add(Category(slug=slug, name=name, description=desc, sort_order=order))
            changed = True
    if changed:
        db.commit()


def slugify_title(title: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.strip().lower()).strip("-")[:60] or "idea"
    return f"{base}-{secrets.token_hex(3)}"


def transition_idea_state(idea: Idea, target_state: str) -> None:
    allowed = ALLOWED_TRANSITIONS.get(idea.state, set())
    if target_state not in allowed:
        raise AppError(
            code="INVALID_STATE_TRANSITION",
            message=f"Cannot move idea from '{idea.state}' to '{target_state}'.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    idea.state = target_state


def get_active_subscription(db: Session, user: User) -> Subscription | None:
    now = datetime.now(UTC)
    return (
        db.query(Subscription)
        .filter(
            Subscription.user_id == user.id,
            Subscription.status.in_(("active", "trial")),
            Subscription.ends_at > now,
        )
        .order_by(Subscription.ends_at.desc())
        .first()
    )


def require_active_subscription_for_publish(db: Session, user: User, idea: Idea) -> Subscription:
    sub = get_active_subscription(db, user)
    if not sub:
        raise AppError(
            code="SUBSCRIPTION_REQUIRED",
            message="An active Basic or Pro subscription is required to publish an idea.",
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
        )
    active_count = (
        db.query(Idea)
        .filter(
            Idea.founder_id == user.id,
            Idea.id != idea.id,
            Idea.state.in_(ACTIVE_IDEA_STATES),
        )
        .count()
    )
    if active_count >= sub.plan.max_active_ideas:
        raise AppError(
            code="PLAN_IDEA_LIMIT",
            message=f"Your {sub.plan.name} plan allows up to {sub.plan.max_active_ideas} active idea(s). Upgrade to Pro for up to 5.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if len(idea.variants) > sub.plan.max_variants:
        raise AppError(
            code="PLAN_VARIANT_LIMIT",
            message=f"Your {sub.plan.name} plan allows up to {sub.plan.max_variants} variants per idea.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return sub


def extend_voting_window(idea: Idea, extra_days: int) -> None:
    if idea.state != "live":
        raise AppError(
            code="IDEA_NOT_LIVE",
            message="Only live ideas can extend their voting window.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if idea.extended_once:
        raise AppError(
            code="ALREADY_EXTENDED",
            message="Voting window can only be extended once.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if extra_days < 1 or extra_days > 7:
        raise AppError(
            code="INVALID_EXTENSION",
            message="Extension must be between 1 and 7 days.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    base_end = idea.voting_ends_at or datetime.now(UTC)
    idea.voting_ends_at = base_end + timedelta(days=extra_days)
    idea.extended_once = True


def close_voting_early(idea: Idea, *, bypass_day7_rule: bool = False) -> None:
    if idea.state != "live":
        raise AppError(
            code="IDEA_NOT_LIVE",
            message="Only live ideas can be closed.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    now = datetime.now(UTC)
    if not bypass_day7_rule and idea.voting_starts_at:
        starts = (
            idea.voting_starts_at
            if idea.voting_starts_at.tzinfo
            else idea.voting_starts_at.replace(tzinfo=UTC)
        )
        if (now - starts) < timedelta(days=7):
            raise AppError(
                code="EARLY_CLOSE_TOO_SOON",
                message="You can close voting early only after day 7 of going live.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
    transition_idea_state(idea, "closed")
    idea.closed_at = now
