from decimal import Decimal

from app.db.models import Document, FinancialPlan, FounderProfile, FundCheck, ScoreSnapshot
from tests.conftest import make_user
from tests.test_explore_responses_rewards_fraud import _make_live_idea


def test_partner_anonymous_teasers_and_post_acceptance_contact_reveal(client, db):
    founder, f_h = make_user(
        db,
        email="f@part.in",
        phone="+919000700001",
        full_name="Secret Founder Name",
        role="founder",
    )
    _, partner_ok_h = make_user(
        db,
        email="p1@part.in",
        phone="+919000700002",
        full_name="Kaveri VC",
        role="partner",
        partner_approved=True,
    )
    _, partner_pend_h = make_user(
        db,
        email="p2@part.in",
        phone="+919000700003",
        full_name="Pending VC",
        role="partner",
        partner_approved=False,
    )
    _, voter_h = make_user(
        db, email="v@part.in", phone="+919000700004", full_name="Voter", role="voter"
    )

    idea, _, _ = _make_live_idea(db, founder)
    idea.state = "funding"
    fp = db.query(FounderProfile).filter(FounderProfile.user_id == founder.id).first()
    fp.verification_status = "approved"
    fp.city = "Chennai"
    db.add(
        FinancialPlan(
            idea_id=idea.id,
            selling_price_inr=Decimal("350"),
            unit_cost_inr=Decimal("150"),
            unit_margin_inr=Decimal("200"),
            break_even_units=200,
            first_batch_cost_inr=Decimal("50000"),
            total_needed_inr=Decimal("250000"),
        )
    )
    db.add(
        ScoreSnapshot(
            idea_id=idea.id,
            n_total=42,
            n_eff=46.0,
            demand_score=81.0,
            score_low=75.0,
            score_high=86.0,
            confidence="Medium",
            interest_score=85.0,
            pledge_score=80.0,
            sentiment_score=78.0,
            price_accept_score=82.0,
            engagement_score=75.0,
            verdict="Go",
            reasons_json={},
            suggestions_json=[],
            variant_winner_json={},
            price_lab_json={},
        )
    )
    db.add(
        Document(
            idea_id=idea.id,
            founder_id=founder.id,
            doc_type="FSSAI",
            stored_filename="compliance_docs/f.pdf",
            original_name="f.pdf",
            mime_type="application/pdf",
            size_bytes=512,
            status="approved",
        )
    )
    db.add(
        FundCheck(
            idea_id=idea.id,
            founder_id=founder.id,
            mode="self_declared",
            available_amount_inr=Decimal("50000"),
            needed_amount_inr=Decimal("250000"),
            funding_gap_inr=Decimal("200000"),
            label="Self declared",
        )
    )
    db.commit()

    # Voter and unapproved partner are blocked
    assert client.get("/api/v1/partners/teasers", headers=voter_h).status_code == 403
    assert client.get("/api/v1/partners/teasers", headers=partner_pend_h).status_code == 403

    # Approved partner sees strictly anonymous teaser (no founder PII!)
    t_res = client.get("/api/v1/partners/teasers", headers=partner_ok_h)
    assert t_res.status_code == 200
    assert t_res.json()["total"] == 1
    assert "Secret Founder Name" not in t_res.text
    assert "f@part.in" not in t_res.text

    # Partner requests introduction
    req = client.post(
        "/api/v1/introductions",
        headers=partner_ok_h,
        json={
            "idea_id": idea.id,
            "message": "We invest in South Indian clean food brands and would love to chat.",
        },
    )
    assert req.status_code == 201
    intro_id = req.json()["introduction"]["id"]
    assert req.json()["introduction"]["founder_contact"] is None  # Still hidden!

    # Founder accepts
    acc = client.post(
        f"/api/v1/introductions/{intro_id}/respond",
        headers=f_h,
        json={"decision": "accepted", "founder_reply": "Happy to meet this week!"},
    )
    assert acc.status_code == 200
    assert acc.json()["introduction"]["status"] == "accepted"

    # Now partner sees founder contact details!
    p_intros = client.get("/api/v1/introductions/partner", headers=partner_ok_h).json()["items"]
    assert p_intros[0]["founder_contact"]["email"] == "f@part.in"
    assert p_intros[0]["founder_contact"]["name"] == "Secret Founder Name"

    # Move status to meeting -> closed
    m = client.patch(
        f"/api/v1/introductions/{intro_id}/status",
        headers=partner_ok_h,
        json={"status": "meeting"},
    )
    assert m.status_code == 200 and m.json()["introduction"]["status"] == "meeting"
