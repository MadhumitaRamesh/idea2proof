from typing import Any


def _linear_intersection(xs: list[float], y_dec: list[float], y_inc: list[float]) -> float | None:
    """Find x where decreasing curve y_dec intersects increasing curve y_inc via linear interpolation."""
    if not xs:
        return None
    diffs = [y_dec[i] - y_inc[i] for i in range(len(xs))]
    if diffs[0] <= 0:
        return round(xs[0], 2)
    if diffs[-1] >= 0:
        return round(xs[-1], 2)

    for i in range(len(xs) - 1):
        d0, d1 = diffs[i], diffs[i + 1]
        if d0 == 0:
            return round(xs[i], 2)
        if d0 > 0 and d1 <= 0:
            # Linear interpolation between (xs[i], d0) and (xs[i+1], d1)
            span = d0 - d1
            if span == 0:
                return round((xs[i] + xs[i + 1]) / 2.0, 2)
            t = d0 / span
            return round(xs[i] + t * (xs[i + 1] - xs[i]), 2)
    return round(xs[len(xs) // 2], 2)


def compute_van_westendorp(price_rows: list[dict[str, int]]) -> dict[str, Any]:
    """
    Standard Van Westendorp Price Sensitivity Meter using the four cumulative curves:
    - too_cheap(p)         = % with too_cheap >= p          (decreasing)
    - bargain(p)           = % with bargain >= p            (decreasing)
    - getting_expensive(p) = % with getting_expensive <= p  (increasing)
    - too_expensive(p)     = % with too_expensive <= p      (increasing)

    Intersections:
    - PMC (Point of Marginal Cheapness): too_cheap intersects getting_expensive
    - OPP (Optimal Price Point):         too_cheap intersects too_expensive
    - IPP (Indifference Price Point):    bargain intersects getting_expensive
    - PME (Point of Marginal Expensiveness): bargain intersects too_expensive

    Because too_cheap <= bargain and getting_expensive <= too_expensive for every respondent,
    PMC <= OPP <= PME and PMC <= IPP <= PME are mathematically guaranteed.
    """
    n = len(price_rows)
    if n == 0:
        return {
            "sample_size": 0,
            "pmc": None,
            "opp": None,
            "ipp": None,
            "pme": None,
            "best_range": None,
            "curves": [],
        }

    all_vals = sorted(
        {
            float(v)
            for row in price_rows
            for v in (
                row["too_cheap"],
                row["bargain"],
                row["getting_expensive"],
                row["too_expensive"],
            )
        }
    )

    tc_curve: list[float] = []
    bg_curve: list[float] = []
    ge_curve: list[float] = []
    te_curve: list[float] = []

    for p in all_vals:
        tc_curve.append(sum(1 for r in price_rows if r["too_cheap"] >= p) / n * 100.0)
        bg_curve.append(sum(1 for r in price_rows if r["bargain"] >= p) / n * 100.0)
        ge_curve.append(sum(1 for r in price_rows if r["getting_expensive"] <= p) / n * 100.0)
        te_curve.append(sum(1 for r in price_rows if r["too_expensive"] <= p) / n * 100.0)

    pmc = _linear_intersection(all_vals, tc_curve, ge_curve)
    opp = _linear_intersection(all_vals, tc_curve, te_curve)
    ipp = _linear_intersection(all_vals, bg_curve, ge_curve)
    pme = _linear_intersection(all_vals, bg_curve, te_curve)

    # Downsample chart points to <= 25 evenly spaced points for crisp UI rendering
    step = max(1, len(all_vals) // 24)
    indices = sorted(set(list(range(0, len(all_vals), step)) + [len(all_vals) - 1]))
    curves = [
        {
            "price": round(all_vals[i], 2),
            "too_cheap": round(tc_curve[i], 1),
            "bargain": round(bg_curve[i], 1),
            "getting_expensive": round(ge_curve[i], 1),
            "too_expensive": round(te_curve[i], 1),
        }
        for i in indices
    ]

    return {
        "sample_size": n,
        "pmc": pmc,
        "opp": opp,
        "ipp": ipp,
        "pme": pme,
        "best_range": [pmc, pme] if pmc is not None and pme is not None else None,
        "curves": curves,
    }
