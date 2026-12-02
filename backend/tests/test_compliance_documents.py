from tests.conftest import make_user
from tests.test_explore_responses_rewards_fraud import _make_live_idea


def test_compliance_checklist_private_document_upload_rbac_and_verifier_review(client, db):
    founder, f_h = make_user(
        db, email="f@comp.in", phone="+919000500001", full_name="Founder Comp", role="founder"
    )
    _, other_f_h = make_user(
        db, email="f2@comp.in", phone="+919000500002", full_name="Other Founder", role="founder"
    )
    _, verifier_h = make_user(
        db, email="ver@comp.in", phone="+919000500003", full_name="Verifier V", role="verifier"
    )
    _, mod_h = make_user(
        db, email="mod@comp.in", phone="+919000500004", full_name="Mod M", role="moderator"
    )

    idea, _, _ = _make_live_idea(db, founder)

    # Checklist includes FSSAI + Udyam + GST + Legal Metrology + unverified local licence
    cl = client.get(f"/api/v1/compliance/ideas/{idea.id}", headers=f_h)
    assert cl.status_code == 200
    items = cl.json()["items"]
    names = [i["licence_name"] for i in items]
    assert any("FSSAI" in n for n in names)
    assert any("Udyam" in n for n in names)
    assert any(i["verify_notice"] == "Verify on the official site" for i in items)

    rule_id = items[0]["id"]
    tick = client.put(
        f"/api/v1/compliance/ideas/{idea.id}/rules/{rule_id}",
        headers=f_h,
        json={"is_checked": True, "notes": "Applied on portal"},
    )
    assert tick.status_code == 200

    # Upload real PDF document
    up = client.post(
        f"/api/v1/documents/ideas/{idea.id}",
        headers=f_h,
        data={"doc_type": "Udyam Certificate", "rule_id": str(rule_id)},
        files={"file": ("udyam.pdf", b"%PDF-1.4\n%test\n%%EOF", "application/pdf")},
    )
    assert up.status_code == 201
    doc_id = up.json()["document"]["id"]

    # Another founder & moderator CANNOT download private document
    assert client.get(f"/api/v1/documents/{doc_id}/download", headers=other_f_h).status_code == 403
    assert client.get(f"/api/v1/documents/{doc_id}/download", headers=mod_h).status_code == 403
    # Owner founder & verifier CAN download
    assert client.get(f"/api/v1/documents/{doc_id}/download", headers=f_h).status_code == 200
    assert client.get(f"/api/v1/documents/{doc_id}/download", headers=verifier_h).status_code == 200

    # Moderator blocked from verifier review endpoint
    assert (
        client.post(
            f"/api/v1/documents/{doc_id}/review",
            headers=mod_h,
            json={"decision": "approved"},
        ).status_code
        == 403
    )

    # Verifier approves
    rev = client.post(
        f"/api/v1/documents/{doc_id}/review",
        headers=verifier_h,
        json={"decision": "approved", "note": "Clear Udyam certificate"},
    )
    assert rev.status_code == 200
    assert rev.json()["status"] == "approved"
