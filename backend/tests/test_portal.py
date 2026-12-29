import hashlib
import hmac
import json
from datetime import datetime, timezone
from unittest.mock import patch
from app.models.membership import WebhookEvent


def _valid_registration_payload(**overrides):
    data = {
        "marol_file_no": "MRL-1042",
        "its_no": "30456789",
        "sector": "Burhani",
        "subsector": "B-2",
        "flat_floor_wing": "Flat 402, 4th Floor, A Wing",
        "mobile_number": "+919820012345",
        "whatsapp_number": "+919820012345",
        "email": "applicant@example.com",
        "consent_accepted": True,
    }
    data.update(overrides)
    return data


def _sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def test_successful_registration_and_n8n_trigger(client, db_session):
    resp = client.post("/api/v1/registrations", json=_valid_registration_payload())
    assert resp.status_code == 201
    body = resp.json()
    assert body["request_id"].startswith("MHM-")
    assert body["status"] == "PENDING_ADMIN_APPROVAL"
    assert "https://wa.me/" in body["whatsapp_click_to_chat_url"]

    events = db_session.query(WebhookEvent).filter_by(event_type="REGISTRATION_SUBMITTED").all()
    assert len(events) == 1
    assert events[0].status == "SUCCESS"


def test_missing_required_fields(client):
    payload = _valid_registration_payload()
    del payload["its_no"]
    del payload["marol_file_no"]
    resp = client.post("/api/v1/registrations", json=payload)
    assert resp.status_code == 422


def test_consent_not_accepted(client):
    resp = client.post("/api/v1/registrations", json=_valid_registration_payload(consent_accepted=False))
    assert resp.status_code == 422


def test_duplicate_registration_blocked(client):
    first = client.post("/api/v1/registrations", json=_valid_registration_payload())
    assert first.status_code == 201

    second = client.post("/api/v1/registrations", json=_valid_registration_payload())
    assert second.status_code == 409


def test_idor_protection_on_lookup(client):
    reg = client.post("/api/v1/registrations", json=_valid_registration_payload()).json()
    resp = client.post(
        "/api/v1/registrations/lookup",
        json={"request_id": reg["request_id"], "its_no": "99999999"},
    )
    assert resp.status_code == 404


def test_admin_approval_and_guidelines_email_workflow(client, db_session):
    reg = client.post("/api/v1/registrations", json=_valid_registration_payload()).json()
    decision_body = json.dumps(
        {
            "request_id": reg["request_id"],
            "decision": "APPROVED",
            "decision_timestamp": datetime.now(timezone.utc).isoformat(),
            "admin_reference": "ADMIN-007",
            "applicant_name": "Hussain Bhai",
            "event_id": "evt-admin-approve-1",
        }
    ).encode("utf-8")

    resp = client.post(
        "/api/v1/integrations/admin-decision",
        content=decision_body,
        headers={
            "Content-Type": "application/json",
            "X-API-Key": "test-admin-key",
            "X-Signature": _sign("test-admin-hmac", decision_body),
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["new_status"] == "APPROVED"
    assert data["duplicate"] is False

    # Verify n8n guidelines email payload was logged
    evt = (
        db_session.query(WebhookEvent)
        .filter_by(direction="OUTBOUND", event_type="ADMIN_DECISION", request_id=reg["request_id"])
        .first()
    )
    assert evt is not None
    assert evt.payload["guidelines_email"]["subject"] == "Maktabat Hamidiyah – Marol | Membership Enrollment Guidelines"
    assert evt.payload["guidelines_email"]["recipient_name"] == "Hussain Bhai"
    assert "iJAMAAT PAYMENT INSTRUCTIONS" in evt.payload["guidelines_email"]["body_text"]


def test_admin_rejection_with_reason(client):
    reg = client.post(
        "/api/v1/registrations",
        json=_valid_registration_payload(its_no="30456790", marol_file_no="MRL-2001"),
    ).json()
    decision_body = json.dumps(
        {
            "request_id": reg["request_id"],
            "decision": "REJECTED",
            "decision_timestamp": datetime.now(timezone.utc).isoformat(),
            "admin_reference": "ADMIN-007",
            "rejection_reason": "Marol File No could not be matched in Jamaat records.",
            "event_id": "evt-admin-reject-1",
        }
    ).encode("utf-8")

    resp = client.post(
        "/api/v1/integrations/admin-decision",
        content=decision_body,
        headers={"Content-Type": "application/json", "X-API-Key": "test-admin-key"},
    )
    assert resp.status_code == 200
    assert resp.json()["new_status"] == "REJECTED"

    lookup = client.post(
        "/api/v1/registrations/lookup",
        json={"request_id": reg["request_id"], "its_no": "30456790"},
    ).json()
    assert lookup["rejection_reason"] == "Marol File No could not be matched in Jamaat records."
    assert lookup["can_upload_receipt"] is False


def test_duplicate_admin_webhook_idempotency_and_auth(client):
    reg = client.post(
        "/api/v1/registrations",
        json=_valid_registration_payload(its_no="30456791", marol_file_no="MRL-2002"),
    ).json()
    decision_body = json.dumps(
        {
            "request_id": reg["request_id"],
            "decision": "APPROVED",
            "decision_timestamp": datetime.now(timezone.utc).isoformat(),
            "admin_reference": "ADMIN-007",
            "event_id": "evt-dup-1",
        }
    ).encode("utf-8")

    # Unauthorized request blocked
    unauth = client.post(
        "/api/v1/integrations/admin-decision",
        content=decision_body,
        headers={"Content-Type": "application/json", "X-API-Key": "wrong-key"},
    )
    assert unauth.status_code == 401

    first = client.post(
        "/api/v1/integrations/admin-decision",
        content=decision_body,
        headers={"Content-Type": "application/json", "X-API-Key": "test-admin-key"},
    )
    assert first.status_code == 200
    assert first.json()["duplicate"] is False

    second = client.post(
        "/api/v1/integrations/admin-decision",
        content=decision_body,
        headers={"Content-Type": "application/json", "X-API-Key": "test-admin-key"},
    )
    assert second.status_code == 200
    assert second.json()["duplicate"] is True


def test_cloudinary_receipt_upload_and_invalid_files(client):
    reg = client.post(
        "/api/v1/registrations",
        json=_valid_registration_payload(its_no="30456792", marol_file_no="MRL-2003"),
    ).json()

    # Cannot upload before approval
    pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"
    early = client.post(
        f"/api/v1/registrations/{reg['request_id']}/receipt",
        data={"its_no": "30456792"},
        files={"file": ("receipt.pdf", pdf_bytes, "application/pdf")},
    )
    assert early.status_code == 400

    # Approve first
    client.post(
        "/api/v1/integrations/admin-decision",
        json={
            "request_id": reg["request_id"],
            "decision": "APPROVED",
            "decision_timestamp": datetime.now(timezone.utc).isoformat(),
            "admin_reference": "ADMIN-007",
            "event_id": "evt-approve-upload-1",
        },
        headers={"X-API-Key": "test-admin-key"},
    )

    # Invalid file type
    bad_ext = client.post(
        f"/api/v1/registrations/{reg['request_id']}/receipt",
        data={"its_no": "30456792"},
        files={"file": ("script.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Spoofed magic bytes
    spoofed = client.post(
        f"/api/v1/registrations/{reg['request_id']}/receipt",
        data={"its_no": "30456792"},
        files={"file": ("fake.pdf", b"NOT_A_PDF_CONTENT", "application/pdf")},
    )
    assert spoofed.status_code == 400

    # Valid PDF upload with mocked Cloudinary
    with patch("app.services.cloudinary_service.cloudinary.uploader.upload") as mock_upload:
        mock_upload.return_value = {
            "public_id": f"maktabat_hamidiyah/receipts/{reg['request_id']}/receipt_abc123",
            "asset_id": "asset_123",
            "version": 1700000000,
            "resource_type": "raw",
            "format": "pdf",
        }
        valid = client.post(
            f"/api/v1/registrations/{reg['request_id']}/receipt",
            data={"its_no": "30456792"},
            files={"file": ("ijaamat_receipt.pdf", pdf_bytes, "application/pdf")},
        )
        assert valid.status_code == 201
        assert valid.json()["status"] == "RECEIPT_SUBMITTED"
        assert mock_upload.call_args.kwargs["type"] == "authenticated"


def test_payment_verification_and_receipt_handoff(client):
    reg = client.post(
        "/api/v1/registrations",
        json=_valid_registration_payload(its_no="30456793", marol_file_no="MRL-2004"),
    ).json()

    client.post(
        "/api/v1/integrations/admin-decision",
        json={
            "request_id": reg["request_id"],
            "decision": "APPROVED",
            "decision_timestamp": datetime.now(timezone.utc).isoformat(),
            "admin_reference": "ADMIN-007",
            "applicant_name": "Mufaddal Bhai",
            "event_id": "evt-approve-handoff-1",
        },
        headers={"X-API-Key": "test-admin-key"},
    )

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    with patch("app.services.cloudinary_service.cloudinary.uploader.upload") as mock_upload:
        mock_upload.return_value = {
            "public_id": f"maktabat_hamidiyah/receipts/{reg['request_id']}/receipt_png1",
            "asset_id": "asset_png1",
            "version": 1700000001,
            "resource_type": "image",
            "format": "png",
        }
        up = client.post(
            f"/api/v1/registrations/{reg['request_id']}/receipt",
            data={"its_no": "30456793"},
            files={"file": ("receipt.png", png_bytes, "image/png")},
        )
        assert up.status_code == 201

    # Verify payment
    ver_payload = {
        "request_id": reg["request_id"],
        "verification_status": "VERIFIED",
        "verification_reference": "PAY-VER-9001",
        "verification_timestamp": datetime.now(timezone.utc).isoformat(),
        "verifier_reference": "FIN-01",
        "event_id": "evt-pay-ver-1",
    }
    ver_resp = client.post(
        "/api/v1/integrations/payment-verification",
        json=ver_payload,
        headers={"X-API-Key": "test-payment-key"},
    )
    assert ver_resp.status_code == 200
    assert ver_resp.json()["new_status"] == "PAYMENT_VERIFIED"
    assert ver_resp.json()["receipt_handoff_ready"] is True

    # Duplicate payment verification event
    dup_ver = client.post(
        "/api/v1/integrations/payment-verification",
        json=ver_payload,
        headers={"X-API-Key": "test-payment-key"},
    )
    assert dup_ver.status_code == 200
    assert dup_ver.json()["duplicate"] is True

    # Receipt handoff endpoint
    handoff = client.get(
        f"/api/v1/integrations/receipt-handoff/{reg['request_id']}",
        headers={"X-API-Key": "test-handoff-key"},
    )
    assert handoff.status_code == 200
    h_data = handoff.json()
    assert h_data["request_id"] == reg["request_id"]
    assert h_data["verification_reference"] == "PAY-VER-9001"
    assert h_data["applicant_name"] == "Mufaddal Bhai"
