import numpy as np

from app.services.financials import calculate_financial_plan
from app.services.pricing import compute_van_westendorp
from app.services.scoring import compute_demand_score_pure, extract_comment_themes
from app.services.simulator import run_risk_simulation


def test_van_westendorp_monotonic_pmc_opp_pme():
    rng = np.random.default_rng(7)
    rows = []
    for _ in range(60):
        tc = int(rng.normal(140, 20))
        bg = tc + int(rng.integers(50, 90))
        ge = bg + int(rng.integers(60, 110))
        te = ge + int(rng.integers(60, 110))
        rows.append(
            {
                "too_cheap": max(50, tc),
                "bargain": max(80, bg),
                "getting_expensive": max(120, ge),
                "too_expensive": max(180, te),
            }
        )
    res = compute_van_westendorp(rows)
    assert res["sample_size"] == 60
    assert res["pmc"] <= res["opp"] <= res["pme"]
    assert res["pmc"] <= res["ipp"] <= res["pme"]
    assert len(res["curves"]) > 0


def test_demand_score_go_tweak_stop_verdicts_and_bootstrap_repeatability():
    variants = [{"id": 1, "name": "Classic"}, {"id": 2, "name": "Spice"}]

    # Strong Go scenario (45 positive responses -> Medium confidence, high score)
    go_responses = [
        {
            "is_flagged": False,
            "is_spam": False,
            "trust_weight": 1.1,
            "buy_intent": "yes",
            "has_pledge": (i % 3 == 0),
            "comment": "Really wonderful roasted filter coffee aroma and clean jaggery packaging, would buy every month!",
            "variant_id": 1 if i < 35 else 2,
            "price_answer": {
                "too_cheap": 120,
                "bargain": 220,
                "getting_expensive": 340,
                "too_expensive": 450,
            },
        }
        for i in range(45)
    ]
    res1 = compute_demand_score_pure(
        responses=go_responses,
        listed_price=280,
        unique_viewers=300,
        saves=35,
        shares=20,
        variants=variants,
    )
    res2 = compute_demand_score_pure(
        responses=go_responses,
        listed_price=280,
        unique_viewers=300,
        saves=35,
        shares=20,
        variants=variants,
    )
    # Seeded bootstrap must be repeatable
    assert res1["demand_score"] == res2["demand_score"]
    assert res1["score_low"] == res2["score_low"]
    assert res1["score_high"] == res2["score_high"]
    assert res1["confidence"] == "Medium"
    assert res1["verdict"] == "Go"
    assert res1["variant_winner"]["status"] == "winner"
    assert res1["variant_winner"]["winner_variant_id"] == 1
    assert len(res1["reasons"]["strongest"]) == 3
    assert len(res1["reasons"]["weakest"]) == 3

    # Low sample with high score -> Tweak + "keep testing"
    low_sample = go_responses[:8]
    res_low = compute_demand_score_pure(
        responses=low_sample,
        listed_price=280,
        unique_viewers=40,
        saves=6,
        shares=3,
        variants=variants,
    )
    assert res_low["confidence"] == "Low"
    assert res_low["verdict"] == "Tweak"
    assert any("keep testing" in s.lower() for s in res_low["suggestions"])
    assert res_low["variant_winner"]["status"] == "too close to call"

    # Weak Stop scenario (40 negative responses -> Medium confidence, low score)
    stop_responses = [
        {
            "is_flagged": False,
            "is_spam": False,
            "trust_weight": 1.0,
            "buy_intent": "no",
            "has_pledge": False,
            "comment": "Terrible overpriced packaging and awful bitter taste, I would never buy this again.",
            "variant_id": 1 if i % 2 == 0 else 2,
            "price_answer": {
                "too_cheap": 40,
                "bargain": 80,
                "getting_expensive": 110,
                "too_expensive": 150,
            },
        }
        for i in range(40)
    ]
    res_stop = compute_demand_score_pure(
        responses=stop_responses,
        listed_price=500,
        unique_viewers=5000,
        saves=2,
        shares=1,
        variants=variants,
    )
    assert res_stop["confidence"] == "Medium"
    assert res_stop["verdict"] == "Stop"
    assert res_stop["demand_score"] < 45


def test_comment_themes_bigrams():
    themes = extract_comment_themes(
        [
            "Love the glass jar packaging and strong filter coffee flavor.",
            "The glass jar feels super premium and filter coffee tastes fresh.",
            "Filter coffee aroma is strong and glass jar is eco friendly.",
        ]
    )
    assert len(themes) >= 2
    bigrams = [t["bigram"] for t in themes]
    assert "glass jar" in bigrams or "filter coffee" in bigrams


def test_risk_simulator_seeded_and_safe_batch():
    sim1 = run_risk_simulation(
        first_batch_units=200,
        selling_price=350,
        variable_cost=140,
        fixed_cost=20000,
        reach=3000,
        pledges_k=30,
        voters_n=100,
        loss_threshold=10000,
    )
    sim2 = run_risk_simulation(
        first_batch_units=200,
        selling_price=350,
        variable_cost=140,
        fixed_cost=20000,
        reach=3000,
        pledges_k=30,
        voters_n=100,
        loss_threshold=10000,
    )
    assert sim1["expected_profit_inr"] == sim2["expected_profit_inr"]
    assert sim1["p10_inr"] <= sim1["p50_inr"] <= sim1["p90_inr"]
    assert sim1["runs"] == 5000
    assert sim1["safe_batch_units"] >= 0


def test_financial_estimator_math():
    out = calculate_financial_plan(
        unit_ingredients_inr=70,
        unit_packaging_inr=30,
        unit_labour_inr=20,
        unit_transport_inr=40,
        setup_equipment_inr=40000,
        setup_licences_inr=10000,
        setup_design_inr=5000,
        setup_marketing_inr=5000,
        selling_price_inr=360,
        first_batch_units=200,
        safety_buffer_pct=20.0,
        monthly_sales_estimate=100,
    )
    assert float(out["unit_cost_inr"]) == 160.0
    assert float(out["unit_margin_inr"]) == 200.0
    assert out["break_even_units"] == 300  # 60000 / 200
    assert float(out["first_batch_cost_inr"]) == 32000.0
    assert float(out["total_needed_inr"]) == 110400.0  # (60000 + 32000) * 1.2
