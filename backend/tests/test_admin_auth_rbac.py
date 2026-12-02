from tests.conftest import make_user


def test_admin_2fa_login_flow_and_non_admin_blocked(client, db):
    make_user(
        db,
        email="sup2fa@adm.in",
        phone="+919800900001",
        full_name="Super 2FA",
        role="super_admin",
    )
    make_user(
        db,
        email="founder2fa@ex.in",
        phone="+919800900002",
        full_name="Regular Founder",
        role="founder",
    )

    # Non-admin blocked from /auth/admin/login
    non_adm = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "founder2fa@ex.in", "password": "StrongPass123"},
    )
    assert non_adm.status_code == 403
    assert non_adm.json()["error"]["code"] == "ADMIN_ONLY"

    # Step 1: Admin enters email + password -> gets challenge token + email OTP
    step1 = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "sup2fa@adm.in", "password": "StrongPass123"},
    )
    assert step1.status_code == 200
    body1 = step1.json()
    assert body1["otp_required"] is True
    challenge = body1["challenge_token"]
    otp_code = body1["otp"]["dev_otp"]

    # Wrong OTP fails
    bad_otp = client.post(
        "/api/v1/auth/admin/verify-otp",
        json={
            "challenge_token": challenge,
            "otp_code": "000000" if otp_code != "000000" else "999999",
        },
    )
    assert bad_otp.status_code == 400

    # Step 2: Correct OTP issues access token + refresh cookie
    step2 = client.post(
        "/api/v1/auth/admin/verify-otp",
        json={"challenge_token": challenge, "otp_code": otp_code},
    )
    assert step2.status_code == 200
    token = step2.json()["access_token"]
    assert step2.json()["user"]["role"] == "super_admin"

    # Admin token can access admin analytics without needing PAN or a subscription
    ana = client.get("/api/v1/admin/analytics", headers={"Authorization": f"Bearer {token}"})
    assert ana.status_code == 200


def test_strict_verifier_and_moderator_isolation(client, db):
    _, verifier_h = make_user(
        db, email="ver.iso@adm.in", phone="+919800900011", full_name="Verifier Iso", role="verifier"
    )
    _, mod_h = make_user(
        db, email="mod.iso@adm.in", phone="+919800900012", full_name="Mod Iso", role="moderator"
    )
    _, super_h = make_user(
        db, email="sup.iso@adm.in", phone="+919800900013", full_name="Super Iso", role="super_admin"
    )

    # Verifier CAN view founders & documents queue, CANNOT view moderation, fraud, partners, audit
    assert client.get("/api/v1/admin/founders", headers=verifier_h).status_code == 200
    assert client.get("/api/v1/documents/queue", headers=verifier_h).status_code == 200
    assert client.get("/api/v1/admin/moderation/ideas", headers=verifier_h).status_code == 403
    assert client.get("/api/v1/admin/fraud", headers=verifier_h).status_code == 403
    assert client.get("/api/v1/admin/partners", headers=verifier_h).status_code == 403
    assert client.get("/api/v1/admin/audit-log", headers=verifier_h).status_code == 403

    # Moderator CAN view moderation & fraud, CANNOT view founder PAN, documents, partners, audit
    assert client.get("/api/v1/admin/moderation/ideas", headers=mod_h).status_code == 200
    assert client.get("/api/v1/admin/fraud", headers=mod_h).status_code == 200
    assert client.get("/api/v1/admin/founders", headers=mod_h).status_code == 403
    assert client.get("/api/v1/documents/queue", headers=mod_h).status_code == 403
    assert client.get("/api/v1/admin/partners", headers=mod_h).status_code == 403
    assert client.get("/api/v1/admin/audit-log", headers=mod_h).status_code == 403

    # Super Admin can access all queues
    for path in (
        "/api/v1/admin/founders",
        "/api/v1/documents/queue",
        "/api/v1/admin/moderation/ideas",
        "/api/v1/admin/fraud",
        "/api/v1/admin/partners",
        "/api/v1/admin/audit-log",
    ):
        assert client.get(path, headers=super_h).status_code == 200
