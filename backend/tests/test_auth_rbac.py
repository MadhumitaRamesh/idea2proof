from tests.conftest import make_user


def test_full_signup_dual_otp_login_refresh_logout_flow(client, db):
    # Weak password rejected
    bad = client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Ananya Iyer",
            "email": "ananya@example.com",
            "phone": "+919876543210",
            "password": "short",
            "role": "founder",
        },
    )
    assert bad.status_code == 422

    # Valid signup
    res = client.post(
        "/api/v1/auth/signup",
        headers={"X-Device-Id": "device-alpha"},
        json={
            "full_name": "Ananya Iyer",
            "email": "ananya@example.com",
            "phone": "+919876543210",
            "password": "StrongPassword1",
            "role": "founder",
            "city": "Chennai",
            "state": "Tamil Nadu",
        },
    )
    assert res.status_code == 201
    data = res.json()
    token = data["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert data["user"]["is_verified"] is False

    # Unverified user blocked from founder routes
    blocked = client.get("/api/v1/founders/profile", headers=headers)
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "VERIFICATION_REQUIRED"

    # Verify email OTP
    email_code = data["otp"]["email"]["dev_otp"]
    v1 = client.post(
        "/api/v1/otp/verify",
        json={
            "channel": "email",
            "target": "ananya@example.com",
            "purpose": "verify_email",
            "code": email_code,
        },
    )
    assert v1.status_code == 200
    assert v1.json()["user"]["email_verified"] is True
    assert v1.json()["user"]["is_verified"] is False

    # Still blocked until phone verified too
    still_blocked = client.get("/api/v1/founders/profile", headers=headers)
    assert still_blocked.status_code == 403

    # Verify phone OTP
    phone_code = data["otp"]["phone"]["dev_otp"]
    v2 = client.post(
        "/api/v1/otp/verify",
        json={
            "channel": "phone",
            "target": "+919876543210",
            "purpose": "verify_phone",
            "code": phone_code,
        },
    )
    assert v2.status_code == 200
    assert v2.json()["user"]["is_verified"] is True

    # Now founder profile works & PAN submission masks PAN
    prof = client.get("/api/v1/founders/profile", headers=headers)
    assert prof.status_code == 200

    pan_res = client.post(
        "/api/v1/founders/pan",
        headers=headers,
        json={"pan": "ABCPA1234Z", "name_on_pan": "Ananya Iyer"},
    )
    assert pan_res.status_code == 200
    assert pan_res.json()["profile"]["pan"]["pan_masked"] == "AB***1234*Z"
    assert "ABCPA1234Z" not in pan_res.text

    # Refresh token rotation works and old refresh token is revoked
    old_cookie = client.cookies.get("i2p_refresh_token")
    assert old_cookie is not None
    ref = client.post("/api/v1/auth/refresh")
    assert ref.status_code == 200
    assert ref.json()["access_token"]
    new_cookie = client.cookies.get("i2p_refresh_token")
    assert new_cookie != old_cookie

    # Logout revokes current refresh token
    out = client.post("/api/v1/auth/logout")
    assert out.status_code == 200
    ref_after = client.post("/api/v1/auth/refresh")
    assert ref_after.status_code == 401


def test_rbac_blocks_cross_role_access(client, db):
    _, voter_h = make_user(
        db, email="v@ex.com", phone="+919000000001", full_name="Voter One", role="voter"
    )
    _, founder_h = make_user(
        db, email="f@ex.com", phone="+919000000002", full_name="Founder One", role="founder"
    )
    _, partner_h = make_user(
        db, email="p@ex.com", phone="+919000000003", full_name="Partner One", role="partner"
    )
    _, verifier_h = make_user(
        db, email="ver@ex.com", phone="+919000000004", full_name="Verifier One", role="verifier"
    )
    _, admin_h = make_user(
        db, email="adm@ex.com", phone="+919000000005", full_name="Admin One", role="super_admin"
    )

    # Non-founders blocked from founder endpoints
    for h in (voter_h, partner_h, verifier_h, admin_h):
        r = client.get("/api/v1/founders/profile", headers=h)
        assert r.status_code == 403
        assert r.json()["error"]["code"] == "FORBIDDEN"

    # Founder allowed on founder endpoint
    assert client.get("/api/v1/founders/profile", headers=founder_h).status_code == 200

    # Non-super-admins blocked from settings admin endpoint
    for h in (voter_h, founder_h, partner_h, verifier_h):
        r = client.get("/api/v1/settings", headers=h)
        assert r.status_code == 403

    # Super admin allowed
    assert client.get("/api/v1/settings", headers=admin_h).status_code == 200


def test_sql_injection_payload_rejected_safely(client, db):
    make_user(
        db, email="real@example.com", phone="+919111111111", full_name="Real User", role="voter"
    )
    sqli = client.post(
        "/api/v1/auth/login",
        json={"email": "admin' OR '1'='1@example.com", "password": "' OR '1'='1"},
    )
    assert sqli.status_code in (401, 422)
    assert "access_token" not in sqli.text
