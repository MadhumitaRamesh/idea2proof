from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from app.services.file_storage import ensure_upload_dir

INK = colors.HexColor("#1B1A17")
SOFT_INK = colors.HexColor("#55504A")
CLAY = colors.HexColor("#B07A5B")
SAND = colors.HexColor("#F6F2EC")
GOOD = colors.HexColor("#3F7D5B")


def _draw_header(c: canvas.Canvas, title: str, subtitle: str) -> float:
    w, h = A4
    c.setFillColor(SAND)
    c.rect(0, h - 38 * mm, w, 38 * mm, fill=1, stroke=0)
    c.setFillColor(INK)
    c.setFont("Times-Bold", 22)
    c.drawString(20 * mm, h - 18 * mm, "Idea2Proof")
    c.setFillColor(CLAY)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(20 * mm, h - 25 * mm, title.upper())
    c.setFillColor(SOFT_INK)
    c.setFont("Helvetica", 9)
    c.drawString(20 * mm, h - 31 * mm, subtitle)
    c.setStrokeColor(CLAY)
    c.setLineWidth(1)
    c.line(20 * mm, h - 38 * mm, w - 20 * mm, h - 38 * mm)
    return h - 48 * mm


def generate_invoice_pdf(
    *,
    invoice_number: str,
    user_name: str,
    user_email: str,
    plan_name: str,
    amount_inr: int,
    gst_inr: int,
    total_inr: int,
    payment_mode: str,
    issued_at: datetime,
) -> str:
    target_dir = ensure_upload_dir("invoices")
    filename = f"{invoice_number}.pdf"
    full_path = target_dir / filename

    c = canvas.Canvas(str(full_path), pagesize=A4)
    y = _draw_header(
        c,
        f"Tax Invoice · {invoice_number}",
        f"Issued on {issued_at.strftime('%d %b %Y %H:%M UTC')} · Mode: {payment_mode}",
    )

    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(20 * mm, y, "Billed To")
    y -= 6 * mm
    c.setFont("Helvetica", 10)
    c.drawString(20 * mm, y, user_name)
    y -= 5 * mm
    c.setFillColor(SOFT_INK)
    c.drawString(20 * mm, y, user_email)
    y -= 14 * mm

    # Line items table
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(20 * mm, y, "Description")
    c.drawRightString(190 * mm, y, "Amount (INR)")
    y -= 3 * mm
    c.setStrokeColor(colors.HexColor("#DCD6CE"))
    c.line(20 * mm, y, 190 * mm, y)
    y -= 8 * mm

    c.setFont("Helvetica", 10)
    c.drawString(20 * mm, y, f"Idea2Proof Subscription — {plan_name} (30 days)")
    c.drawRightString(190 * mm, y, f"Rs {amount_inr:,}")
    y -= 7 * mm

    c.drawString(20 * mm, y, "GST (included / sandbox)")
    c.drawRightString(190 * mm, y, f"Rs {gst_inr:,}")
    y -= 5 * mm
    c.line(120 * mm, y, 190 * mm, y)
    y -= 8 * mm

    c.setFont("Helvetica-Bold", 12)
    c.drawString(120 * mm, y, "Total Paid")
    c.drawRightString(190 * mm, y, f"Rs {total_inr:,}")
    y -= 20 * mm

    c.setFillColor(SOFT_INK)
    c.setFont("Helvetica", 8.5)
    c.drawString(
        20 * mm,
        y,
        "Note: Payments processed in mock or razorpay_test mode are test transactions for validation.",
    )
    y -= 5 * mm
    c.drawString(
        20 * mm,
        y,
        "Idea2Proof never holds investor money and never sells equity shares.",
    )

    c.showPage()
    c.save()
    return f"invoices/{filename}"


def generate_certificate_pdf(
    *,
    user_id: int,
    user_name: str,
    quality_responses: int,
    total_points: int,
    level_name: str,
) -> str:
    target_dir = ensure_upload_dir("certificates")
    filename = f"certificate_user_{user_id}.pdf"
    full_path = target_dir / filename

    c = canvas.Canvas(str(full_path), pagesize=A4)
    w, h = A4
    c.setFillColor(SAND)
    c.rect(0, 0, w, h, fill=1, stroke=0)

    c.setStrokeColor(CLAY)
    c.setLineWidth(2)
    c.rect(16 * mm, 16 * mm, w - 32 * mm, h - 32 * mm, fill=0, stroke=1)

    c.setFillColor(CLAY)
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(w / 2, h - 55 * mm, "CERTIFICATE OF CONTRIBUTION")

    c.setFillColor(INK)
    c.setFont("Times-Bold", 32)
    c.drawCentredString(w / 2, h - 76 * mm, "Idea2Proof")

    c.setFillColor(SOFT_INK)
    c.setFont("Helvetica", 12)
    c.drawCentredString(w / 2, h - 98 * mm, "This certifies that")

    c.setFillColor(INK)
    c.setFont("Times-Italic", 28)
    c.drawCentredString(w / 2, h - 118 * mm, user_name)

    c.setFillColor(SOFT_INK)
    c.setFont("Helvetica", 11)
    c.drawCentredString(
        w / 2,
        h - 138 * mm,
        f"has contributed {quality_responses} thoughtful, verified product evaluations",
    )
    c.drawCentredString(
        w / 2,
        h - 146 * mm,
        f"earning {total_points} community points and achieving {level_name} status.",
    )

    c.setFillColor(GOOD)
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(
        w / 2,
        h - 170 * mm,
        f"Issued on {datetime.now(UTC).strftime('%d %B %Y')}",
    )
    c.showPage()
    c.save()
    return f"certificates/{filename}"


def generate_pitch_pack_pdf(
    *,
    idea_id: int,
    version: int,
    data: dict[str, Any],
) -> str:
    target_dir = ensure_upload_dir("pitch_packs")
    filename = f"pitch_idea_{idea_id}_v{version}.pdf"
    full_path = target_dir / filename

    c = canvas.Canvas(str(full_path), pagesize=A4)
    w, h = A4
    y = _draw_header(
        c,
        f"Founder Pitch Pack · v{version}",
        f"Generated {datetime.now(UTC).strftime('%d %b %Y')} · Readiness Score {data.get('funding_readiness_score', 0)}/100",
    )

    def section(heading: str, lines: list[str]) -> None:
        nonlocal y
        if y < 45 * mm:
            c.showPage()
            y = h - 25 * mm
        c.setFillColor(CLAY)
        c.setFont("Helvetica-Bold", 11)
        c.drawString(20 * mm, y, heading.upper())
        y -= 5.5 * mm
        c.setFillColor(INK)
        c.setFont("Helvetica", 9.5)
        for line in lines:
            # Wrap long lines cleanly at ~92 chars
            remaining = str(line)
            while len(remaining) > 92:
                split_at = remaining.rfind(" ", 0, 92)
                if split_at <= 0:
                    split_at = 92
                c.drawString(20 * mm, y, remaining[:split_at])
                remaining = remaining[split_at:].strip()
                y -= 4.8 * mm
                if y < 22 * mm:
                    c.showPage()
                    y = h - 25 * mm
                    c.setFont("Helvetica", 9.5)
            c.drawString(20 * mm, y, remaining)
            y -= 5.2 * mm
            if y < 22 * mm:
                c.showPage()
                y = h - 25 * mm
                c.setFont("Helvetica", 9.5)
        y -= 4 * mm

    section(
        "1. Product Summary",
        [
            f"Title: {data.get('title', '-')}",
            f"Category: {data.get('category', '-')} | Listed Price: Rs {data.get('listed_price_inr', 0):,}",
            f"Target Audience: {data.get('target_audience', '-')}",
            f"Problem: {data.get('problem', '-')}",
            f"Solution: {data.get('solution', '-')}",
        ],
    )

    snap = data.get("score") or {}
    section(
        "2. Demand Validation & Verdict",
        [
            f"Demand Score: {snap.get('demand_score', 0)}/100 (90% range: {snap.get('score_low', 0)} - {snap.get('score_high', 0)})",
            f"Confidence: {snap.get('confidence', 'Low')} (Effective sample n_eff: {snap.get('n_eff', 0)}, total responses: {snap.get('n_total', 0)})",
            f"Verdict: {snap.get('verdict', 'Not enough data yet')}",
            f"Breakdown — Interest: {snap.get('interest_score', 0)}, Pledge: {snap.get('pledge_score', 0)}, Sentiment: {snap.get('sentiment_score', 0)}, Price Acceptance: {snap.get('price_accept_score', 0)}, Engagement: {snap.get('engagement_score', 0)}",
        ],
    )

    price_lab = data.get("price_lab") or {}
    section(
        "3. Price Discovery Lab (Van Westendorp)",
        [
            f"Acceptable Price Range (PMC to PME): Rs {price_lab.get('pmc', '-')} to Rs {price_lab.get('pme', '-')}",
            f"Optimal Price Point (OPP): Rs {price_lab.get('opp', '-')} | Indifference Price (IPP): Rs {price_lab.get('ipp', '-')}",
        ],
    )

    risk = data.get("risk") or {}
    section(
        "4. Risk Simulation Summary (5,000 Monte Carlo runs)",
        [
            f"Chance of Profit: {risk.get('chance_of_profit_pct', '-')}% | Expected Profit: Rs {risk.get('expected_profit_inr', '-')}",
            f"Profit Percentiles — P10: Rs {risk.get('p10_inr', '-')}, P50: Rs {risk.get('p50_inr', '-')}, P90: Rs {risk.get('p90_inr', '-')}",
            f"Recommended Safe First Batch Size: {risk.get('safe_batch_units', '-')} units",
            "Note: Estimate based on observed pledge rate and founder reach assumptions.",
        ],
    )

    fin = data.get("financials") or {}
    section(
        "5. Financials & Funding Need",
        [
            f"Unit Cost: Rs {fin.get('unit_cost_inr', '-')} | Selling Price: Rs {fin.get('selling_price_inr', '-')} | Unit Margin: Rs {fin.get('unit_margin_inr', '-')}",
            f"Break-even Units: {fin.get('break_even_units', '-')} | First Batch Cost: Rs {fin.get('first_batch_cost_inr', '-')}",
            f"Total Money Needed (incl. buffer): Rs {fin.get('total_needed_inr', '-')} | Payback: {fin.get('payback_months', '-')} months",
            f"Available Funds: Rs {data.get('available_funds_inr', 0):,} ({data.get('funds_label', 'Not checked')}) | Funding Gap: Rs {data.get('funding_gap_inr', 0):,}",
        ],
    )

    section(
        "6. Compliance & Verification Status",
        [
            f"Identity Verification: {data.get('identity_status', 'pending')}",
            f"Compliance Documents Approved: {data.get('docs_approved', 0)} of {data.get('docs_total', 0)}",
            f"Funding Readiness Score: {data.get('funding_readiness_score', 0)}/100",
        ],
    )

    section(
        "7. Plain-English Explanation of the Demand Score",
        [
            "Idea2Proof calculates Demand Score (0-100) from five trust-weighted signals:",
            "30% Buying Interest (yes/maybe/no), 30% Pledge Rate (non-binding promises to buy),",
            "15% Comment Sentiment (VADER polarity), 15% Price Acceptance vs listed price,",
            "and 10% Engagement (response, save, and share rates). Flagged responses receive weight 0.",
            "Idea2Proof does not hold investor funds or sell shares; it facilitates introductions only.",
        ],
    )

    c.showPage()
    c.save()
    return f"pitch_packs/{filename}"


def ensure_file_exists(path: Path) -> bool:
    return path.exists() and path.is_file()
