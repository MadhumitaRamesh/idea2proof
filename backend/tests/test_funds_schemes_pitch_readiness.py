from decimal import Decimal

from app.db.models import Document, FinancialPlan, FounderProfile, ScoreSnapshot
from tests.conftest import make_user
from tests.test_explore_responses_rewards_fraud import _make_live_idea


def test_funds_check_schemes_pitch_pdf_and_funding_readiness(client, db):
    founder, f_h = make_user(
        db, email="f@fund.in", phone="+919000600001", full_name="Divya Subramanian", role="founder"
    )
    idea, _, _ = _make_live_idea(db, founder)

    # Approve founder identity
    fp = db.query(FounderProfile).filter(FounderProfile.user_id == founder.id).first()
    fp.verification_status = "approved"
    fp.state = "Tamil Nadu"

    # Add Financial Plan (total needed = 200,000)
    db.add(
        FinancialPlan(
            idea_id=idea.id,
            selling_price_inr=Decimal("350"),
            unit_cost_inr=Decimal("150"),
            unit_margin_inr=Decimal("200"),
            break_even_units=250,
            first_batch_cost_inr=Decimal("50000"),
            total_needed_inr=Decimal("200000"),
            payback_months=Decimal("8.5"),
        )
    )
    # Add Go ScoreSnapshot with Medium confidence
    db.add(
        ScoreSnapshot(
            idea_id=idea.id,
            n_total=45,
            n_eff=48.5,
            demand_score=78.4,
            score_low=73.0,
            score_high=83.2,
            confidence="Medium",
            interest_score=82.0,
            pledge_score=76.0,
            sentiment_score=75.0,
            price_accept_score=80.0,
            engagement_score=74.0,
            verdict="Go",
            reasons_json={"strongest": ["Interest"], "weakest": ["Engagement"]},
            suggestions_json=["Ready for compliance"],
            variant_winner_json={"status": "winner"},
            price_lab_json={"pmc": 240, "opp": 320, "ipp": 330, "pme": 420},
        )
    )
    # Add approved document
    db.add(
        Document(
            idea_id=idea.id,
            founder_id=founder.id,
            doc_type="FSSAI Registration",
            stored_filename="compliance_docs/mock.pdf",
            original_name="fssai.pdf",
            mime_type="application/pdf",
            size_bytes=1024,
            status="approved",
        )
    )
    db.commit()

    # Check funds (aa_mock)
    fc = client.post(
        f"/api/v1/funds/ideas/{idea.id}/check",
        headers=f_h,
        json={"mode": "aa_mock", "available_amount_inr": 60000},
    )
    assert fc.status_code == 201
    assert fc.json()["check"]["funding_gap_inr"] == 140000.0
    assert fc.json()["check"]["sandbox"] is True
    assert fc.json()["check"]["consent_id"].startswith("AA-MOCK-")

    # Readiness should be 100/100 and partner eligible!
    ready = client.get(f"/api/v1/pitch/ideas/{idea.id}/readiness", headers=f_h)
    assert ready.status_code == 200
    assert ready.json()["readiness"]["score"] == 100
    assert ready.json()["readiness"]["partner_eligible"] is True

    # Generate Pitch Pack PDF and download it
    gen = client.post(f"/api/v1/pitch/ideas/{idea.id}/generate", headers=f_h)
    assert gen.status_code == 201
    pack_id = gen.json()["pitch_pack"]["id"]
    pdf = client.get(f"/api/v1/pitch/{pack_id}/pdf", headers=f_h)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-")

    # Schemes finder returns >= 20 real schemes & filters by state
    all_schemes = client.get("/api/v1/schemes").json()
    assert all_schemes["total"] >= 20
    tn_schemes = client.get("/api/v1/schemes?state=Tamil Nadu&sector=food-and-beverage").json()
    assert any("TANSEED" in s["name"] for s in tn_schemes["items"])
    assert any("PMFME" in s["name"] for s in tn_schemes["items"])
    assert tn_schemes["items"][0]["cta_label"] == "Apply on the official site"

    # Save scheme toggle works
    sid = tn_schemes["items"][0]["id"]
    sv = client.post(f"/api/v1/schemes/{sid}/save", headers=f_h)
    assert sv.status_code == 200 and sv.json()["saved"] is True

    # Loan guide available
    lg = client.get("/api/v1/schemes/loan-guide")
    assert lg.status_code == 200
    assert len(lg.json()["steps"]) >= 4
