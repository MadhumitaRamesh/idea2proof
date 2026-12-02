from typing import Any

from sqlalchemy.orm import Session

from app.db.models import Setting

DEFAULT_SETTINGS: dict[str, tuple[Any, str]] = {
    "score_weights": (
        {
            "interest": 0.30,
            "pledge": 0.30,
            "sentiment": 0.15,
            "price_accept": 0.15,
            "engagement": 0.10,
        },
        "Demand Score component weights (must sum to 1.0).",
    ),
    "verdict_thresholds": (
        {
            "go_min_score": 70,
            "tweak_min_score": 45,
            "confidence_medium_neff": 30,
            "confidence_high_neff": 100,
            "variant_lead_min_points": 10,
            "variant_min_neff": 30,
        },
        "Demand Verdict and confidence thresholds.",
    ),
    "risk_simulator": (
        {
            "runs": 5000,
            "seed": 42,
            "safe_batch_max_loss_prob": 0.15,
            "triangular_low": 0.20,
            "triangular_mode": 0.35,
            "triangular_high": 0.50,
        },
        "Monte Carlo risk simulation defaults.",
    ),
    "reward_rules": (
        {
            "response_with_comment_points": 10,
            "min_comment_words": 15,
            "response_basic_points": 5,
            "pledge_points": 20,
            "referral_verified_points": 5,
            "spotted_early_points": 50,
            "daily_points_cap": 100,
            "daily_responses_cap": 30,
            "certificate_min_quality_responses": 25,
            "levels": [
                {"name": "Taster", "min_points": 0},
                {"name": "Insider", "min_points": 200},
                {"name": "Trendsetter", "min_points": 1000},
            ],
        },
        "Voter reward points, caps, and levels.",
    ),
    "voting_windows": (
        {
            "allowed_durations": [7, 14, 30],
            "early_close_min_days": 7,
            "max_extension_days": 7,
        },
        "Idea voting window rules.",
    ),
    "funding_readiness": (
        {
            "min_partner_score": 75,
            "weights": {
                "identity": 20,
                "idea_approved": 10,
                "demand": 30,
                "financial_plan": 20,
                "documents": 15,
                "no_fraud": 5,
            },
        },
        "Funding Readiness Score weights and partner visibility gate.",
    ),
    "feature_flags": (
        {
            "free_trial_enabled": False,
            "free_trial_days": 7,
            "comment_summarizer_enabled": False,
        },
        "Platform feature flags.",
    ),
    "prohibited_words": (
        [
            "weapon",
            "explosive",
            "narcotic",
            "cocaine",
            "counterfeit",
            "ponzi",
            "pyramid scheme",
            "gambling",
            "scam",
            "tobacco",
            "vape",
            "illegal drug",
        ],
        "Prohibited words blocked during idea moderation.",
    ),
}


def ensure_default_settings(db: Session) -> None:
    existing = {row.key for row in db.query(Setting).all()}
    changed = False
    for key, (val, desc) in DEFAULT_SETTINGS.items():
        if key not in existing:
            db.add(Setting(key=key, value_json=val, description=desc))
            changed = True
    if changed:
        db.commit()


def get_setting(db: Session, key: str) -> Any:
    row = db.get(Setting, key)
    if row is not None:
        return row.value_json
    if key in DEFAULT_SETTINGS:
        return DEFAULT_SETTINGS[key][0]
    return None
