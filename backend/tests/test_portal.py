import csv
import io
from datetime import datetime, timezone
from unittest.mock import patch
from openpyxl import load_workbook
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


def _admin_headers(client) -> dict[str, str]:
    resp = client.post(
        "/api/v1/admin/login",
        json={"username": "test_admin", "password": "test_admin_pass"},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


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


def test_admin_auth_required_and_invalid_login(client):
    assert client.get("/api/v1/admin/registrations").status_code == 401
    assert client.get("/api/v1/admin/registrations/export?format=csv").status_code == 401

    bad_login = client.post(
        "/api/v1/admin/login",
        json={"username": "test_admin", "password": "wrong_password"},
    )
    assert bad_login.status_code == 401


def test_admin_dashboard_filter_and_csv_xlsx_export(client):
    reg = client.post(
        "/api/v1/registrations",
        json=_valid_registration_payload(its_no="30456780", marol_file_no="MRL-3001"),
    ).json()
    headers = _admin_headers(client)

    today = datetime.now(timezone.utc).date().isoformat()
    listing = client.get(
        f"/api/v1/admin/registrations?status=PENDING_ADMIN_APPROVAL&date_from={today}&date_to={today}",
        headers=headers,
    )
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["request_id"] == reg["request_id"]

    expected_headers = [
        "Marol File Number",
        "ITS Number",
        "Sector",
        "Subsector",
        "Flat / Floor Number and Wing",
        "Mobile Number",
        "WhatsApp Number",
        "Email ID",
        "Request ID",
        "Submission timestamp",
        "Consent status",
    ]

    # CSV export
    csv_resp = client.get("/api/v1/admin/registrations/export?format=csv", headers=headers)
    assert csv_resp.status_code == 200
    rows = list(csv.reader(io.StringIO(csv_resp.content.decode("utf-8-sig"))))
    assert rows[0] == expected_headers
    assert rows[1][0] == "MRL-3001"
    assert rows[1][1] == "30456780"
    assert rows[1][8] == reg["request_id"]
    assert rows[1][10].startswith("Accepted")

    # XLSX export
    xlsx_resp = client.get("/api/v1/admin/registrations/export?format=xlsx", headers=headers)
    assert xlsx_resp.status_code == 200
    wb = load_workbook(io.BytesIO(xlsx_resp.content))
    ws = wb.active
    xlsx_headers = [cell.value for cell in ws[1]]
    assert xlsx_headers == expected_headers
    assert ws.cell(row=2, column=9).value == reg["request_id"]


def test_admin_manual_approval_attestation_and_duplicate_protection(client, db_session):
    reg = client.post("/api/v1/registrations", json=_valid_registration_payload()).json()
    headers = _admin_headers(client)

    # Cannot approve without confirming external-platform entry
    unconfirmed = client.post(
        f"/api/v1/admin/registrations/{reg['request_id']}/approve",
        json={"external_entry_confirmed": False},
        headers=headers,
    )
    assert unconfirmed.status_code == 422

    # Approve with explicit attestation
    approve = client.post(
        f"/api/v1/admin/registrations/{reg['request_id']}/approve",
        json={"external_entry_confirmed": True, "applicant_name": "Hussain Bhai"},
        headers=headers,
    )
    assert approve.status_code == 200
    body = approve.json()
    assert body["new_status"] == "APPROVED"
    assert body["external_entry_confirmed"] is True
    assert body["admin_reference"] == "test_admin"

    # Verify n8n guidelines email payload was logged
    events = (
        db_session.query(WebhookEvent)
        .filter_by(direction="OUTBOUND", event_type="ADMIN_DECISION", request_id=reg["request_id"])
        .all()
    )
    assert len(events) == 1
    assert events[0].payload["guidelines_email"]["subject"] == "Maktabat Hamidiyah – Marol | Membership Enrollment Guidelines"
    assert events[0].payload["guidelines_email"]["recipient_name"] == "Hussain Bhai"

    # Duplicate approval must be rejected (409) and must not send another email
    dup = client.post(
        f"/api/v1/admin/registrations/{reg['request_id']}/approve",
        json={"external_entry_confirmed": True},
        headers=headers,
    )
    assert dup.status_code == 409
    assert (
        db_session.query(WebhookEvent)
        .filter_by(direction="OUTBOUND", event_type="ADMIN_DECISION", request_id=reg["request_id"])
        .count()
        == 1
    )


def test_admin_rejection_requires_reason(client):
    reg = client.post(
        "/api/v1/registrations",
        json=_valid_registration_payload(its_no="30456790", marol_file_no="MRL-2001"),
    ).json()
    headers = _admin_headers(client)

    missing_reason = client.post(
        f"/api/v1/admin/registrations/{reg['request_id']}/reject",
        json={"rejection_reason": ""},
        headers=headers,
    )
    assert missing_reason.status_code == 422

    reject = client.post(
        f"/api/v1/admin/registrations/{reg['request_id']}/reject",
        json={"rejection_reason": "Marol File No could not be matched in Jamaat records."},
        headers=headers,
    )
    assert reject.status_code == 200
    assert reject.json()["new_status"] == "REJECTED"

    lookup = client.post(
        "/api/v1/registrations/lookup",
        json={"request_id": reg["request_id"], "its_no": "30456790"},
    ).json()
    assert lookup["rejection_reason"] == "Marol File No could not be matched in Jamaat records."
    assert lookup["can_upload_receipt"] is False


def test_cloudinary_receipt_upload_and_invalid_files(client):
    reg = client.post(
        "/api/v1/registrations",
        json=_valid_registration_payload(its_no="30456792", marol_file_no="MRL-2003"),
    ).json()
    headers = _admin_headers(client)

    # Cannot upload before approval
    pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"
    early = client.post(
        f"/api/v1/registrations/{reg['request_id']}/receipt",
        data={"its_no": "30456792"},
        files={"file": ("receipt.pdf", pdf_bytes, "application/pdf")},
    )
    assert early.status_code == 400

    # Approve via admin portal
    client.post(
        f"/api/v1/admin/registrations/{reg['request_id']}/approve",
        json={"external_entry_confirmed": True},
        headers=headers,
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
    headers = _admin_headers(client)

    client.post(
        f"/api/v1/admin/registrations/{reg['request_id']}/approve",
        json={"external_entry_confirmed": True, "applicant_name": "Mufaddal Bhai"},
        headers=headers,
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

    dup_ver = client.post(
        "/api/v1/integrations/payment-verification",
        json=ver_payload,
        headers={"X-API-Key": "test-payment-key"},
    )
    assert dup_ver.status_code == 200
    assert dup_ver.json()["duplicate"] is True

    handoff = client.get(
        f"/api/v1/integrations/receipt-handoff/{reg['request_id']}",
        headers={"X-API-Key": "test-handoff-key"},
    )
    assert handoff.status_code == 200
    h_data = handoff.json()
    assert h_data["request_id"] == reg["request_id"]
    assert h_data["verification_reference"] == "PAY-VER-9001"
    assert h_data["applicant_name"] == "Mufaddal Bhai"


def test_in_portal_admin_receipt_preview_and_payment_verification(client):
    reg = client.post(
        "/api/v1/registrations",
        json=_valid_registration_payload(its_no="30456795", marol_file_no="MRL-2006"),
    ).json()
    headers = _admin_headers(client)

    client.post(
        f"/api/v1/admin/registrations/{reg['request_id']}/approve",
        json={"external_entry_confirmed": True, "applicant_name": "Zainab Bai"},
        headers=headers,
    )

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    with patch("app.services.cloudinary_service.cloudinary.uploader.upload") as mock_upload:
        mock_upload.return_value = {
            "public_id": f"maktabat_hamidiyah/receipts/{reg['request_id']}/receipt_png2",
            "asset_id": "asset_png2",
            "version": 1700000002,
            "resource_type": "image",
            "format": "png",
        }
        up = client.post(
            f"/api/v1/registrations/{reg['request_id']}/receipt",
            data={"its_no": "30456795"},
            files={"file": ("receipt2.png", png_bytes, "image/png")},
        )
        assert up.status_code == 201

    with patch(
        "app.services.cloudinary_service.cloudinary.utils.cloudinary_url",
        return_value=("https://res.cloudinary.com/test-cloud/image/authenticated/s--sig--/receipt_png2", {}),
    ):
        url_resp = client.get(
            f"/api/v1/admin/registrations/{reg['request_id']}/receipt-url",
            headers=headers,
        )
        assert url_resp.status_code == 200
        assert "https://res.cloudinary.com/" in url_resp.json()["signed_url"]

    # Rejecting payment requires notes
    bad_reject = client.post(
        f"/api/v1/admin/registrations/{reg['request_id']}/verify-payment",
        json={"verification_status": "REJECTED", "notes": ""},
        headers=headers,
    )
    assert bad_reject.status_code == 422

    # Verify payment directly from Admin Portal
    verify_resp = client.post(
        f"/api/v1/admin/registrations/{reg['request_id']}/verify-payment",
        json={"verification_status": "VERIFIED", "notes": "Screenshot verified in portal"},
        headers=headers,
    )
    assert verify_resp.status_code == 200
    assert verify_resp.json()["new_status"] == "PAYMENT_VERIFIED"
    assert verify_resp.json()["receipt_handoff_ready"] is True
