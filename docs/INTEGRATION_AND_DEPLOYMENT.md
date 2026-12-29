# Maktabat Hamidiyah – Marol | Integration, n8n, Cloudinary & Deployment Guide

## 1. Architecture Overview

This repository implements **OUR NEW MEMBERSHIP PORTAL** (React + Vite + TypeScript frontend, FastAPI + SQLAlchemy + PostgreSQL backend, Cloudinary authenticated receipt storage, and self-hosted n8n email automation).

### Manual Admin Workflow (No External Admin API)
The existing independent admin platform does **not** have an API or webhook integration. Instead:
1. Applicants submit registrations on our portal (`PENDING_ADMIN_APPROVAL`).
2. Authorised admins log into `/admin/login` on our portal, filter applications by status/date, and export CSV or Excel (`.xlsx`).
3. Admins manually enter/copy the applicant details into the existing independent admin platform.
4. Returning to our portal, admins click **Approve** (with an explicit confirmation dialog attesting that manual entry in the existing platform is complete) or **Reject** (with a mandatory reason).
5. Approval/rejection updates PostgreSQL, records an audit event, and triggers the n8n email workflow.

Subsequent stages integrate with:
1. **External Payment Verification Team** (`POST /api/v1/integrations/payment-verification`)
2. **External Receipt Generation Team** (`GET /api/v1/integrations/receipt-handoff/{request_id}` + optional outbound webhook)

---

## 2. Database Schema (PostgreSQL)

Defined in [membership.py](file:///c:/Users/Abcom/OneDrive/Desktop/Internship%20data%20IGG/RegistrationForm/backend/app/models/membership.py):
- `membership_registrations`: Applicant details (8 required fields), `consent_accepted`, `consent_statement`, `consent_timestamp`, `request_id`, `status` (`ApplicationStatus` enum), timestamps.
- `admin_decisions`: 1-to-1 decision record (`APPROVED`/`REJECTED`), `admin_reference`, `decision_timestamp`, `rejection_reason`, `external_event_id` (unique idempotency key).
- `payment_receipts`: Cloudinary `public_id`, `asset_id`, `version`, `resource_type`, `file_format`, `original_filename`, `mime_type`, `file_size_bytes`, `is_authenticated_asset=true`.
- `payment_verifications`: `verification_status` (`VERIFIED`/`REJECTED`), `verification_reference` (unique), `verifier_reference`, `verification_timestamp`, `external_event_id`.
- `status_audit_logs`: Full immutable transition history (`from_status`, `to_status`, `actor_type`, `actor_reference`, `remarks`, `created_at`).
- `portal_settings`: Configurable placeholders (`effective_date`, `membership_fees`, `venue`, `library_timings`, `contact_email`, `contact_phone`, `ijaamat_url`).
- `webhook_events`: Inbound & outbound webhook audit log and idempotency tracking.

---

## 3. Cloudinary Setup Instructions

1. Log in to your Cloudinary Console and copy your **Cloud Name** (`CLOUDINARY_CLOUD_NAME`).
2. Set `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, and `CLOUDINARY_API_SECRET` in `.env` (never commit `.env`).
3. Receipts are uploaded with `type="authenticated"` so they are **never publicly accessible**. Only authorised backend services can generate short-lived signed URLs via `CloudinaryReceiptService.generate_signed_download_url()`.
4. Validation enforced before upload:
   - Allowed MIME types: `image/jpeg`, `image/png`, `image/webp`, `application/pdf`
   - Extension must match MIME type
   - Magic-byte header verification
   - Max file size: `MAX_RECEIPT_FILE_SIZE_MB` (default `5` MB)

---

## 4. Self-Hosted n8n (`localhost:5678`) Setup

Import the three JSON workflows from `n8n/workflows/`:
1. `01_registration_submitted.json` → Webhook path: `/webhook/mhm-registration-submitted`
2. `02_admin_decision.json` → Webhook path: `/webhook/mhm-admin-decision`
3. `03_receipt_submitted.json` → Webhook path: `/webhook/mhm-receipt-submitted`

In n8n:
1. Configure an **SMTP** credential in n8n Credentials (never in source code) and attach it to each **Send Email** node.
2. Set `MHM_SMTP_FROM_EMAIL` in your n8n environment variables.
3. Activate all three workflows.

### Example Webhook Payloads Sent by FastAPI to n8n

**A. Registration Submitted**
```json
{
  "event": "REGISTRATION_SUBMITTED",
  "request_id": "MHM-2026-A1B2C3D4",
  "marol_file_no": "MRL-1042",
  "its_no": "30456789",
  "recipient_email": "applicant@example.com",
  "status": "PENDING_ADMIN_APPROVAL"
}
```

**B. Admin Decision (`APPROVED`)**
```json
{
  "event": "ADMIN_DECISION",
  "decision": "APPROVED",
  "request_id": "MHM-2026-A1B2C3D4",
  "its_no": "30456789",
  "recipient_email": "applicant@example.com",
  "guidelines_email": {
    "subject": "Maktabat Hamidiyah – Marol | Membership Enrollment Guidelines",
    "recipient_name": "Member (ITS: 30456789)",
    "recipient_email": "applicant@example.com",
    "body_text": "..."
  }
}
```

**C. Receipt Submitted**
```json
{
  "event": "RECEIPT_SUBMITTED",
  "request_id": "MHM-2026-A1B2C3D4",
  "receipt_id": 1,
  "original_filename": "ijaamat_receipt.pdf",
  "file_size_bytes": 102400,
  "status": "RECEIPT_SUBMITTED",
  "verification_team_email": "[TO_BE_CONFIGURED_CONTACT_EMAIL]"
}
```

---

## 5. External Integration Contracts

### A. Protected Admin Portal Endpoints (Internal to Our Portal)
- `POST /api/v1/admin/login` — Returns signed Bearer token (`ADMIN_PORTAL_USERNAME` / `ADMIN_PORTAL_PASSWORD`).
- `GET /api/v1/admin/registrations` — Filter by `status`, `date_from`, `date_to`, `search`.
- `GET /api/v1/admin/registrations/export?format=csv|xlsx` — Exports all 11 required columns.
- `POST /api/v1/admin/registrations/{request_id}/approve` — Requires `{ "external_entry_confirmed": true }`.
- `POST /api/v1/admin/registrations/{request_id}/reject` — Requires `{ "rejection_reason": "..." }`.

### B. External Payment Verification → `POST /api/v1/integrations/payment-verification`
Headers:
- `X-API-Key: <PAYMENT_VERIFICATION_API_KEY>`
- `X-Signature: sha256=<HMAC_SHA256_HEX>` (optional/recommended)

Body:
```json
{
  "request_id": "MHM-2026-A1B2C3D4",
  "verification_status": "VERIFIED",
  "verification_reference": "PAY-VER-9001",
  "verification_timestamp": "2026-12-29T11:30:00Z",
  "verifier_reference": "FIN-01",
  "notes": "Verified against iJamaat settlement report",
  "event_id": "unique-idempotency-id"
}
```
**Alternative if verification team has no API:** An authorised verifier can trigger this endpoint via a protected n8n Form / internal webhook bridge after reviewing the receipt notification email.

### C. Receipt Generation Team Handoff (Pull or Webhook Push)
This portal **does not generate receipts**. Once payment is `PAYMENT_VERIFIED`, the receipt team can:
- Pull via `GET /api/v1/integrations/receipt-handoff/{request_id}` with `X-API-Key: <RECEIPT_HANDOFF_API_KEY>`, OR
- Receive an automatic POST to `RECEIPT_HANDOFF_WEBHOOK_URL` with the `ReceiptHandoffPayload` JSON.

---

## 6. Running & Deploying

1. Start PostgreSQL:
   ```powershell
   docker compose up -d
   ```
2. Start Backend:
   ```powershell
   cd backend
   .\.venv\Scripts\uvicorn app.main:app --reload --port 8000
   ```
3. Start Frontend:
   ```powershell
   cd frontend
   npm run dev
   ```
