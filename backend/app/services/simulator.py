from typing import Any

import numpy as np


def run_risk_simulation(
    *,
    first_batch_units: int,
    selling_price: float,
    variable_cost: float,
    fixed_cost: float,
    reach: int,
    pledges_k: int,
    voters_n: int,
    loss_threshold: float = 0.0,
    tri_low: float = 0.20,
    tri_mode: float = 0.35,
    tri_high: float = 0.50,
    max_loss_prob: float = 0.15,
    runs: int = 5000,
    seed: int = 42,
) -> dict[str, Any]:
    rng = np.random.default_rng(seed)

    alpha = max(1.0, float(pledges_k) + 1.0)
    beta = max(1.0, float(max(0, voters_n - pledges_k)) + 1.0)

    p = rng.beta(alpha, beta, size=runs)
    s = rng.triangular(tri_low, tri_mode, tri_high, size=runs)
    demand = reach * p * s

    sales = np.minimum(demand, float(first_batch_units))
    profit = sales * selling_price - first_batch_units * variable_cost - fixed_cost

    chance_of_profit = float(np.mean(profit > 0.0) * 100.0)
    expected_profit = float(np.mean(profit))
    p10, p50, p90 = [float(x) for x in np.percentile(profit, [10, 50, 90])]
    chance_loss_gt_threshold = float(np.mean(profit < -abs(loss_threshold)) * 100.0)

    # Safe first batch size: largest U from a grid where P(profit < 0) <= max_loss_prob
    grid_max = max(first_batch_units * 2, 1000)
    step = max(10, grid_max // 40)
    grid = np.arange(step, grid_max + step, step, dtype=float)
    safe_batch = 0
    for u in grid:
        prof_u = np.minimum(demand, u) * selling_price - u * variable_cost - fixed_cost
        loss_prob = float(np.mean(prof_u < 0.0))
        if loss_prob <= max_loss_prob:
            safe_batch = int(u)

    # Histogram (12 bins) for clean Recharts visualization
    counts, edges = np.histogram(profit, bins=12)
    histogram = [
        {
            "bin_label": f"₹{int((edges[i] + edges[i + 1]) / 2):,}",
            "midpoint": round(float((edges[i] + edges[i + 1]) / 2), 0),
            "runs": int(counts[i]),
        }
        for i in range(len(counts))
    ]

    return {
        "runs": runs,
        "seed": seed,
        "chance_of_profit_pct": round(chance_of_profit, 1),
        "expected_profit_inr": round(expected_profit, 2),
        "p10_inr": round(p10, 2),
        "p50_inr": round(p50, 2),
        "p90_inr": round(p90, 2),
        "loss_threshold_inr": round(abs(loss_threshold), 2),
        "chance_of_losing_more_than_threshold_pct": round(chance_loss_gt_threshold, 1),
        "safe_batch_units": safe_batch,
        "max_loss_prob_pct": round(max_loss_prob * 100.0, 1),
        "histogram": histogram,
        "assumptions": {
            "pledges_k": pledges_k,
            "voters_n": voters_n,
            "reach": reach,
            "pledge_to_purchase_triangular": [tri_low, tri_mode, tri_high],
            "first_batch_units": first_batch_units,
            "selling_price_inr": selling_price,
            "variable_cost_inr": variable_cost,
            "fixed_cost_inr": fixed_cost,
        },
        "disclaimer": (
            "Estimate only. Simulation assumes demand = reach × Beta(k+1, n-k+1) × "
            f"Triangular({tri_low}, {tri_mode}, {tri_high}). Adjust inputs to stress-test your plan."
        ),
    }
