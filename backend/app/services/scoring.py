import re
from collections import Counter, defaultdict
from typing import Any

import numpy as np
from sqlalchemy.orm import Session
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from app.db.models import (
    CommentTheme,
    Idea,
    IdeaEvent,
    Pledge,
    PriceAnswer,
    Response,
    ScoreSnapshot,
)
from app.services.pricing import compute_van_westendorp
from app.services.rewards import award_spotted_early_for_go_idea
from app.services.settings_service import get_setting

_vader = SentimentIntensityAnalyzer()

STOP_WORDS = {
    "the",
    "and",
    "for",
    "that",
    "this",
    "with",
    "from",
    "have",
    "will",
    "would",
    "could",
    "should",
    "about",
    "there",
    "their",
    "they",
    "them",
    "been",
    "being",
    "very",
    "much",
    "more",
    "some",
    "into",
    "just",
    "like",
    "really",
    "also",
    "only",
    "when",
    "what",
    "which",
    "while",
    "your",
    "ours",
    "ourselves",
    "does",
    "done",
    "make",
    "made",
    "good",
    "nice",
    "product",
    "idea",
    "price",
    "item",
    "think",
    "feel",
    "want",
    "need",
    "using",
    "used",
    "are",
    "was",
    "were",
    "has",
    "had",
    "not",
    "but",
    "you",
    "can",
    "all",
    "its",
    "too",
    "per",
    "out",
    "our",
    "one",
    "two",
    "any",
    "how",
    "who",
    "why",
    "may",
    "might",
}


class CommentSummarizer:
    """Optional summarizer interface, switched off by default via feature_flags."""

    def summarize(self, comments: list[str], *, enabled: bool = False) -> str | None:
        if not enabled or not comments:
            return None
        return f"Summary of {len(comments)} verified comments."


def extract_comment_themes(comments: list[str]) -> list[dict[str, Any]]:
    bigram_counts: Counter = Counter()
    bigram_sentiments: dict[str, list[float]] = defaultdict(list)

    for text in comments:
        if not text or not text.strip():
            continue
        compound = float(_vader.polarity_scores(text)["compound"])
        tokens = [tok for tok in re.findall(r"[a-zA-Z]{3,}", text.lower()) if tok not in STOP_WORDS]
        seen_in_comment: set[str] = set()
        for i in range(len(tokens) - 1):
            bg = f"{tokens[i]} {tokens[i + 1]}"
            bigram_counts[bg] += 1
            if bg not in seen_in_comment:
                bigram_sentiments[bg].append(compound)
                seen_in_comment.add(bg)

    top = bigram_counts.most_common(5)
    return [
        {
            "bigram": bg,
            "count": cnt,
            "avg_sentiment": round(
                sum(bigram_sentiments[bg]) / max(1, len(bigram_sentiments[bg])), 3
            ),
        }
        for bg, cnt in top
    ]


def _score_from_arrays(
    *,
    weights: dict[str, float],
    w_arr: np.ndarray,
    intent_arr: np.ndarray,
    pledge_arr: np.ndarray,
    sent_arr: np.ndarray,
    has_sent_arr: np.ndarray,
    price_arr: np.ndarray,
    has_price_arr: np.ndarray,
    engagement_val: float,
) -> tuple[float, dict[str, float], str | None]:
    n_eff = float(np.sum(w_arr))
    if n_eff <= 0:
        return (
            0.0,
            {
                "interest": 0.0,
                "pledge": 0.0,
                "sentiment": 0.5,
                "price_accept": 0.0,
                "engagement": engagement_val,
            },
            "not enough comments",
        )

    interest = float(np.sum(w_arr * intent_arr) / n_eff)
    weighted_pledge_rate = float(np.sum(w_arr * pledge_arr) / n_eff)
    pledge = min(1.0, weighted_pledge_rate / 0.20)

    sent_mask = (has_sent_arr > 0) & (w_arr > 0)
    sent_count = int(np.sum(sent_mask))
    if sent_count < 5:
        sentiment = 0.5
        sentiment_note = "not enough comments"
    else:
        sentiment = float(np.sum(w_arr[sent_mask] * sent_arr[sent_mask]) / np.sum(w_arr[sent_mask]))
        sentiment_note = None

    price_mask = (has_price_arr > 0) & (w_arr > 0)
    if int(np.sum(price_mask)) == 0:
        price_accept = 0.5
    else:
        price_accept = float(
            np.sum(w_arr[price_mask] * price_arr[price_mask]) / np.sum(w_arr[price_mask])
        )

    score = 100.0 * (
        weights["interest"] * interest
        + weights["pledge"] * pledge
        + weights["sentiment"] * sentiment
        + weights["price_accept"] * price_accept
        + weights["engagement"] * engagement_val
    )
    return (
        round(score, 2),
        {
            "interest": round(interest * 100.0, 1),
            "pledge": round(pledge * 100.0, 1),
            "sentiment": round(sentiment * 100.0, 1),
            "price_accept": round(price_accept * 100.0, 1),
            "engagement": round(engagement_val * 100.0, 1),
        },
        sentiment_note,
    )


def compute_demand_score_pure(
    *,
    responses: list[dict[str, Any]],
    listed_price: float,
    unique_viewers: int,
    saves: int,
    shares: int,
    variants: list[dict[str, Any]],
    weights: dict[str, float] | None = None,
    thresholds: dict[str, Any] | None = None,
    bootstrap_resamples: int = 300,
    seed: int = 42,
) -> dict[str, Any]:
    weights = weights or {
        "interest": 0.30,
        "pledge": 0.30,
        "sentiment": 0.15,
        "price_accept": 0.15,
        "engagement": 0.10,
    }
    thresholds = thresholds or {
        "go_min_score": 70,
        "tweak_min_score": 45,
        "confidence_medium_neff": 30,
        "confidence_high_neff": 100,
        "variant_lead_min_points": 10,
        "variant_min_neff": 30,
    }

    n_total = len(responses)
    if n_total == 0:
        return {
            "n_total": 0,
            "n_eff": 0.0,
            "demand_score": 0.0,
            "score_low": 0.0,
            "score_high": 0.0,
            "confidence": "Low",
            "components": {
                "interest": 0.0,
                "pledge": 0.0,
                "sentiment": 50.0,
                "price_accept": 0.0,
                "engagement": 0.0,
            },
            "sentiment_note": "not enough comments",
            "verdict": "Not enough data yet",
            "reasons": {"strongest": [], "weakest": []},
            "suggestions": ["Share your idea link to collect at least 30 verified responses."],
            "variant_winner": {
                "status": "too close to call",
                "winner_variant_id": None,
                "shares": [],
            },
            "price_lab": compute_van_westendorp([]),
            "comment_themes": [],
        }

    w_list: list[float] = []
    intent_list: list[float] = []
    pledge_list: list[float] = []
    sent_list: list[float] = []
    has_sent_list: list[int] = []
    price_list: list[float] = []
    has_price_list: list[int] = []
    price_rows: list[dict[str, int]] = []
    clean_comments: list[str] = []

    intent_map = {"yes": 1.0, "maybe": 0.5, "no": 0.0}
    variant_weights: dict[int, float] = defaultdict(float)

    for r in responses:
        w = 0.0 if r.get("is_flagged") else float(r.get("trust_weight", 1.0))
        w_list.append(w)
        intent_list.append(intent_map.get(r.get("buy_intent", "no"), 0.0))
        pledge_list.append(1.0 if r.get("has_pledge") else 0.0)

        comment = (r.get("comment") or "").strip()
        if comment and not r.get("is_spam") and w > 0:
            compound = float(_vader.polarity_scores(comment)["compound"])
            sent_list.append((compound + 1.0) / 2.0)
            has_sent_list.append(1)
            clean_comments.append(comment)
        else:
            sent_list.append(0.5)
            has_sent_list.append(0)

        pa = r.get("price_answer")
        if pa and w > 0:
            price_rows.append(pa)
            ge = float(pa["getting_expensive"])
            te = float(pa["too_expensive"])
            if listed_price <= ge:
                price_list.append(1.0)
            elif listed_price <= te:
                price_list.append(0.5)
            else:
                price_list.append(0.0)
            has_price_list.append(1)
        else:
            price_list.append(0.0)
            has_price_list.append(0)

        if w > 0 and r.get("variant_id") is not None:
            variant_weights[int(r["variant_id"])] += w

    w_arr = np.array(w_list, dtype=float)
    intent_arr = np.array(intent_list, dtype=float)
    pledge_arr = np.array(pledge_list, dtype=float)
    sent_arr = np.array(sent_list, dtype=float)
    has_sent_arr = np.array(has_sent_list, dtype=int)
    price_arr = np.array(price_list, dtype=float)
    has_price_arr = np.array(has_price_list, dtype=int)

    n_eff = round(float(np.sum(w_arr)), 2)
    denom_viewers = max(unique_viewers, n_total, 1)
    response_rate = n_total / denom_viewers
    engagement_val = 0.5 * min(1.0, response_rate / 0.10) + 0.5 * min(
        1.0, (saves + shares) / (0.10 * denom_viewers)
    )

    score, components, sentiment_note = _score_from_arrays(
        weights=weights,
        w_arr=w_arr,
        intent_arr=intent_arr,
        pledge_arr=pledge_arr,
        sent_arr=sent_arr,
        has_sent_arr=has_sent_arr,
        price_arr=price_arr,
        has_price_arr=has_price_arr,
        engagement_val=engagement_val,
    )

    # Seeded bootstrap 90% range (300 resamples)
    rng = np.random.default_rng(seed)
    boot_scores: list[float] = []
    for _ in range(bootstrap_resamples):
        idx = rng.integers(0, n_total, size=n_total)
        b_score, _, _ = _score_from_arrays(
            weights=weights,
            w_arr=w_arr[idx],
            intent_arr=intent_arr[idx],
            pledge_arr=pledge_arr[idx],
            sent_arr=sent_arr[idx],
            has_sent_arr=has_sent_arr[idx],
            price_arr=price_arr[idx],
            has_price_arr=has_price_arr[idx],
            engagement_val=engagement_val,
        )
        boot_scores.append(b_score)
    score_low = round(float(np.percentile(boot_scores, 5)), 1)
    score_high = round(float(np.percentile(boot_scores, 95)), 1)

    med_n = float(thresholds.get("confidence_medium_neff", 30))
    high_n = float(thresholds.get("confidence_high_neff", 100))
    if n_eff < med_n:
        confidence = "Low"
    elif n_eff < high_n:
        confidence = "Medium"
    else:
        confidence = "High"

    go_min = float(thresholds.get("go_min_score", 70))
    tweak_min = float(thresholds.get("tweak_min_score", 45))

    if score >= go_min and confidence != "Low":
        verdict = "Go"
    elif (tweak_min <= score < go_min) or (score >= go_min and confidence == "Low"):
        verdict = "Tweak"
    elif score < tweak_min and confidence != "Low":
        verdict = "Stop"
    else:
        verdict = "Not enough data yet"

    # Plain sentences for 3 strongest & 3 weakest components
    label_map = {
        "interest": "Buying interest",
        "pledge": "Pledge commitment",
        "sentiment": "Comment sentiment",
        "price_accept": "Price acceptance",
        "engagement": "Audience engagement",
    }
    sorted_comps = sorted(components.items(), key=lambda kv: kv[1], reverse=True)
    strongest = [f"{label_map[k]} is strong at {v:.0f}/100." for k, v in sorted_comps[:3]]
    weakest = [f"{label_map[k]} needs work at {v:.0f}/100." for k, v in sorted_comps[-3:]]

    price_lab = compute_van_westendorp(price_rows)
    suggestions: list[str] = []
    if score >= go_min and confidence == "Low":
        suggestions.append(
            f"Strong early signal, but confidence is Low (n_eff={n_eff:.1f}). Keep testing until you reach at least {int(med_n)} effective responses."
        )
    if components["price_accept"] < 65 and price_lab.get("best_range"):
        lo, hi = price_lab["best_range"]
        suggestions.append(
            f"Listed price ₹{int(listed_price)} faces resistance. Test pricing within your Price Lab sweet spot: ₹{int(lo)} to ₹{int(hi)} (optimal ₹{int(price_lab['opp'])})."
        )
    if components["pledge"] < 55:
        suggestions.append(
            "Pledge conversion is modest. Clarify your launch batch reward or add a smaller starter pack variant."
        )
    if components["engagement"] < 55:
        suggestions.append(
            "Boost saves and shares by uploading crisp product photos and sharing your referral link with local buyer groups."
        )
    if sentiment_note:
        suggestions.append(
            "Collect at least 5 detailed voter comments to unlock full comment sentiment scoring."
        )
    if not suggestions:
        suggestions.append(
            "Demand signals are healthy across components. Proceed to your financial plan and compliance checklist."
        )

    # Variant winner (>=10 point lead and n_eff >= 30)
    total_vw = sum(variant_weights.values())
    shares_out = []
    for v in variants:
        vw = variant_weights.get(int(v["id"]), 0.0)
        pct = round((vw / total_vw) * 100.0, 1) if total_vw > 0 else 0.0
        shares_out.append({"variant_id": v["id"], "name": v["name"], "share_pct": pct})
    shares_out.sort(key=lambda x: x["share_pct"], reverse=True)

    lead_min = float(thresholds.get("variant_lead_min_points", 10))
    var_min_neff = float(thresholds.get("variant_min_neff", 30))
    if (
        len(shares_out) >= 2
        and n_eff >= var_min_neff
        and (shares_out[0]["share_pct"] - shares_out[1]["share_pct"]) >= lead_min
    ):
        variant_winner = {
            "status": "winner",
            "winner_variant_id": shares_out[0]["variant_id"],
            "winner_name": shares_out[0]["name"],
            "lead_points": round(shares_out[0]["share_pct"] - shares_out[1]["share_pct"], 1),
            "shares": shares_out,
        }
    elif len(shares_out) == 1 and n_eff >= var_min_neff:
        variant_winner = {
            "status": "single_variant",
            "winner_variant_id": shares_out[0]["variant_id"],
            "winner_name": shares_out[0]["name"],
            "lead_points": 100.0,
            "shares": shares_out,
        }
    else:
        variant_winner = {
            "status": "too close to call",
            "winner_variant_id": None,
            "winner_name": None,
            "lead_points": (
                round(shares_out[0]["share_pct"] - shares_out[1]["share_pct"], 1)
                if len(shares_out) >= 2
                else 0.0
            ),
            "shares": shares_out,
        }

    themes = extract_comment_themes(clean_comments)

    return {
        "n_total": n_total,
        "n_eff": n_eff,
        "demand_score": score,
        "score_low": score_low,
        "score_high": score_high,
        "confidence": confidence,
        "components": components,
        "sentiment_note": sentiment_note,
        "verdict": verdict,
        "reasons": {"strongest": strongest, "weakest": weakest},
        "suggestions": suggestions,
        "variant_winner": variant_winner,
        "price_lab": price_lab,
        "comment_themes": themes,
    }


def recompute_and_store_snapshot(db: Session, idea_id: int) -> ScoreSnapshot:
    idea = db.get(Idea, idea_id)
    if not idea:
        raise ValueError(f"Idea {idea_id} not found")

    weights = get_setting(db, "score_weights")
    thresholds = get_setting(db, "verdict_thresholds")

    db_responses = db.query(Response).filter(Response.idea_id == idea_id).all()
    active_pledge_users = {
        p.user_id
        for p in db.query(Pledge)
        .filter(
            Pledge.idea_id == idea_id,
            Pledge.status.in_(("pledged", "charge_pending", "charged_test")),
        )
        .all()
    }
    price_by_resp = {
        pa.response_id: {
            "too_cheap": pa.too_cheap,
            "bargain": pa.bargain,
            "getting_expensive": pa.getting_expensive,
            "too_expensive": pa.too_expensive,
        }
        for pa in db.query(PriceAnswer).filter(PriceAnswer.idea_id == idea_id).all()
    }

    resp_dicts = [
        {
            "is_flagged": r.is_flagged,
            "is_spam": r.is_spam,
            "trust_weight": float(r.trust_weight),
            "buy_intent": r.buy_intent,
            "has_pledge": r.user_id in active_pledge_users,
            "comment": r.comment,
            "variant_id": r.variant_id,
            "price_answer": price_by_resp.get(r.id),
        }
        for r in db_responses
    ]

    events = db.query(IdeaEvent).filter(IdeaEvent.idea_id == idea_id).all()
    unique_viewers = len(
        {(e.user_id or e.device_id or e.id) for e in events if e.event_type == "view"}
    )
    saves = sum(1 for e in events if e.event_type == "save")
    shares = sum(1 for e in events if e.event_type == "share")

    variants = [{"id": v.id, "name": v.name} for v in idea.variants]
    computed = compute_demand_score_pure(
        responses=resp_dicts,
        listed_price=float(idea.listed_price_inr),
        unique_viewers=unique_viewers,
        saves=saves,
        shares=shares,
        variants=variants,
        weights=weights,
        thresholds=thresholds,
    )

    snap = ScoreSnapshot(
        idea_id=idea_id,
        n_total=computed["n_total"],
        n_eff=computed["n_eff"],
        demand_score=computed["demand_score"],
        score_low=computed["score_low"],
        score_high=computed["score_high"],
        confidence=computed["confidence"],
        interest_score=computed["components"]["interest"],
        pledge_score=computed["components"]["pledge"],
        sentiment_score=computed["components"]["sentiment"],
        sentiment_note=computed["sentiment_note"],
        price_accept_score=computed["components"]["price_accept"],
        engagement_score=computed["components"]["engagement"],
        verdict=computed["verdict"],
        reasons_json=computed["reasons"],
        suggestions_json=computed["suggestions"],
        variant_winner_json=computed["variant_winner"],
        price_lab_json=computed["price_lab"],
    )
    db.add(snap)

    # Refresh comment themes
    db.query(CommentTheme).filter(CommentTheme.idea_id == idea_id).delete()
    for theme in computed["comment_themes"]:
        db.add(
            CommentTheme(
                idea_id=idea_id,
                bigram=theme["bigram"],
                count=theme["count"],
                avg_sentiment=theme["avg_sentiment"],
            )
        )

    # Award +50 Spotted Early bonus to pledgers when verdict is Go!
    if computed["verdict"] == "Go":
        award_spotted_early_for_go_idea(db, idea_id)

    db.commit()
    db.refresh(snap)
    return snap
