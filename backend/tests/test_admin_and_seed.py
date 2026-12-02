from app.seed.seeder import seed_database
from tests.conftest import make_user


def test_seed_is_idempotent_and_creates_all_stages(db):
    s1 = seed_database(db, voter_count=120)
    assert s1["total_ideas"] == 6
    assert s1["total_responses"] >= 100

    # Running a second time is safe and creates zero duplicates
    s2 = seed_database(db, voter_count=120)
    assert s2["total_ideas"] == 6
    assert s2["total_users"] == s1["total_users"]


def test_admin_analytics_queues_audit_csv_and_demo_tools(client, db):
    seed_database(db, voter_count=80)
    _, admin_h = make_user(
        db, email="sup@adm.in", phone="+919000800001", full_name="Super Adm", role="super_admin"
    )
    _, voter_h = make_user(
        db, email="vot@adm.in", phone="+919000800002", full_name="Regular Voter", role="voter"
    )

    # Voter blocked from admin analytics & audit log
    assert client.get("/api/v1/admin/analytics", headers=voter_h).status_code == 403
    assert client.get("/api/v1/admin/audit-log", headers=voter_h).status_code == 403

    # Public stats works unauthenticated
    pub = client.get("/api/v1/admin/public-stats")
    assert pub.status_code == 200
    assert pub.json()["ideas_tested"] == 6

    # Admin analytics returns overview, verdict split, and 6-gate conversion
    ana = client.get("/api/v1/admin/analytics", headers=admin_h)
    assert ana.status_code == 200
    data = ana.json()
    assert data["overview"]["total_ideas"] == 6
    assert data["verdict_split"]["Go"] >= 1
    assert len(data["gate_conversion"]) == 6

    # Audit CSV export works
    csv_res = client.get("/api/v1/admin/audit-log/export.csv", headers=admin_h)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "action,entity_type" in csv_res.text

    # Demo tools: add synthetic batch & fast forward a live idea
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
