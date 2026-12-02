from app.db.models import Document, FinancialPlan, FundCheck, Idea, ScoreSnapshot
from app.seed.seeder import seed_database
from tests.conftest import make_user


def test_seed_is_idempotent_and_creates_flagship_gate5_idea(db):
    s1 = seed_database(db, voter_count=160)
    assert s1["total_ideas"] == 7
    assert s1["total_responses"] >= 140

    # Verify flagship Food & Beverage idea at Gate 5 (funds_check)
    flagship = db.query(Idea).filter(Idea.slug == "demo-nilgiri-spiced-cold-brew-flagship").first()
    assert flagship is not None
    assert flagship.state == "funds_check"
    assert flagship.category.slug == "food-and-beverage"
    assert flagship.is_demo is True

    snap = (
        db.query(ScoreSnapshot)
        .filter(ScoreSnapshot.idea_id == flagship.id)
        .order_by(ScoreSnapshot.computed_at.desc())
        .first()
    )
    assert snap is not None
    assert snap.n_total >= 140
    assert float(snap.demand_score) > 75.0
    assert snap.confidence in ("Medium", "High")
    assert snap.verdict == "Go"
    assert snap.price_lab_json.get("opp") is not None

    fin = db.query(FinancialPlan).filter(FinancialPlan.idea_id == flagship.id).first()
    assert fin is not None
    assert fin.risk_results_json is not None

    docs = db.query(Document).filter(Document.idea_id == flagship.id).all()
    doc_statuses = {d.status for d in docs}
    assert doc_statuses == {"approved", "pending", "reupload_requested"}

    # Gate 5 ready for founder to run funds check
    assert db.query(FundCheck).filter(FundCheck.idea_id == flagship.id).first() is None

    # Running seed a second time creates zero duplicates
    s2 = seed_database(db, voter_count=160)
    assert s2["total_ideas"] == 7
    assert s2["total_users"] == s1["total_users"]

    # reset_demo preserves non-demo users while wiping/reseeding demo rows
    real_user, _ = make_user(
        db,
        email="real.keep@example.com",
        phone="+919888888888",
        full_name="Keep Real User",
        role="voter",
    )
    seed_database(db, reset_demo=True, voter_count=160)
    from app.db.models import User

    assert db.get(User, real_user.id) is not None
    assert db.query(Idea).filter(Idea.is_demo.is_(True)).count() == 7


def test_admin_analytics_queues_audit_csv_and_demo_tools(client, db):
    seed_database(db, voter_count=160)
    _, admin_h = make_user(
        db, email="sup@adm.in", phone="+919000800001", full_name="Super Adm", role="super_admin"
    )
    _, voter_h = make_user(
        db, email="vot@adm.in", phone="+919000800002", full_name="Regular Voter", role="voter"
    )

    assert client.get("/api/v1/admin/analytics", headers=voter_h).status_code == 403
    assert client.get("/api/v1/admin/audit-log", headers=voter_h).status_code == 403

    pub = client.get("/api/v1/admin/public-stats")
    assert pub.status_code == 200
    assert pub.json()["ideas_tested"] == 7

    ana = client.get("/api/v1/admin/analytics", headers=admin_h)
    assert ana.status_code == 200
    data = ana.json()
    assert data["overview"]["total_ideas"] == 7
    assert data["verdict_split"]["Go"] >= 2
    assert len(data["gate_conversion"]) == 6

    csv_res = client.get("/api/v1/admin/audit-log/export.csv", headers=admin_h)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "action,entity_type" in csv_res.text

    explore = client.get("/api/v1/explore").json()["items"]
    live_id = explore[0]["id"]
    syn = client.post(
        f"/api/v1/admin/demo/ideas/{live_id}/synthetic-responses",
        headers=admin_h,
        json={"count": 15, "profile": "go"},
    )
    assert syn.status_code == 200
    assert syn.json()["added"] == 15

    ff = client.post(f"/api/v1/admin/demo/ideas/{live_id}/fast-forward", headers=admin_h)
    assert ff.status_code == 200
    assert ff.json()["state"] == "verdict_ready"
