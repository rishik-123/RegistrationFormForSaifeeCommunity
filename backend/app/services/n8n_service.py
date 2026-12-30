from datetime import datetime, timezone
from typing import Any
import httpx
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.models.membership import MembershipRegistration, PortalSetting, WebhookEvent

OFFICIAL_GUIDELINES_SUBJECT = "Maktabat Hamidiyah – Marol | Membership Enrollment Guidelines"


def _get_portal_config_map(db: Session) -> dict[str, str]:
    settings = get_settings()
    defaults = {
        "effective_date": settings.PORTAL_EFFECTIVE_DATE,
        "membership_fees": settings.PORTAL_MEMBERSHIP_FEES,
        "venue": settings.PORTAL_VENUE,
        "library_timings": settings.PORTAL_LIBRARY_TIMINGS,
        "contact_email": settings.PORTAL_CONTACT_EMAIL,
        "contact_phone": settings.PORTAL_CONTACT_PHONE,
        "ijaamat_url": settings.PORTAL_IJAAMAT_URL,
        "receipt_upload_url": settings.PORTAL_RECEIPT_UPLOAD_URL,
    }
    rows = db.query(PortalSetting).all()
    for row in rows:
        defaults[row.key] = row.value
    return defaults


def build_guidelines_email_payload(
    db: Session,
    registration: MembershipRegistration,
    decision_timestamp: datetime,
) -> dict[str, Any]:
    cfg = _get_portal_config_map(db)
    recipient_name = registration.applicant_name or f"Member (ITS: {registration.its_no})"

    body_text = f"""Dear {recipient_name},

Salaam-e-Jameel,

ACCEPTANCE NOTIFICATION
Your membership registration request for Maktabat Hamidiyah – Marol has been approved.
- Request Reference: {registration.request_id}
- ITS Number: {registration.its_no}
- Marol File No: {registration.marol_file_no}
- Approval Date: {decision_timestamp.strftime('%Y-%m-%d %H:%M UTC')}

MEMBERSHIP EFFECTIVE DATE
{cfg['effective_date']}

FEE STRUCTURE
{cfg['membership_fees']}

ENROLLMENT CONFIRMATION PROCESS
1. Complete the applicable membership fee payment externally via the official iJamaat App or iJamaat web portal.
2. Save your payment confirmation / transaction receipt (image or PDF).
3. Return to the Maktabat Hamidiyah – Marol Membership Portal to upload your payment receipt.
4. Your enrollment will be confirmed once the payment verification team verifies your receipt.

iJAMAAT PAYMENT INSTRUCTIONS
- Portal / App: {cfg['ijaamat_url']}
- Log in with your authorised iJamaat credentials and complete the applicable Maktabat Hamidiyah – Marol membership fee payment.
- Please do not share card, UPI, or iJamaat login credentials with anyone.

PAYMENT RECEIPT UPLOAD INSTRUCTIONS
- Upload your receipt at: {cfg['receipt_upload_url']}
- Enter your Request Reference ({registration.request_id}) and ITS Number ({registration.its_no}).
- Accepted formats: JPEG, PNG, WEBP, or PDF (up to {get_settings().MAX_RECEIPT_FILE_SIZE_MB} MB).

VENUE & LIBRARY TIMINGS
- Venue: {cfg['venue']}
- Timings: {cfg['library_timings']}

LIBRARY RULES
- Members must abide by all library conduct, borrowing, and care guidelines issued by Maktabat Hamidiyah – Marol.
- Books and resources must be returned on or before the due date in good condition.
- Membership privileges are non-transferable.

DISCONTINUATION POLICY
- Members wishing to discontinue their membership must notify the library administration in advance and clear all pending dues or borrowed items.

RE-ENROLLMENT POLICY
- Former members seeking re-enrollment must submit a fresh membership request and complete applicable enrollment formalities and fees.

OFFICIAL CONTACT DETAILS
- Email: {cfg['contact_email']}
- Phone: {cfg['contact_phone']}

With warm regards,
Maktabat Hamidiyah – Marol Administration
"""

    return {
        "subject": OFFICIAL_GUIDELINES_SUBJECT,
        "recipient_name": recipient_name,
        "recipient_email": registration.email,
        "its_no": registration.its_no,
        "request_id": registration.request_id,
        "marol_file_no": registration.marol_file_no,
        "config": cfg,
        "body_text": body_text,
    }


class N8nWorkflowService:
    def __init__(self) -> None:
        self.settings = get_settings()

    def _post_webhook(
        self,
        db: Session,
        event_type: str,
        target_url: str,
        request_id: str,
        payload: dict[str, Any],
    ) -> None:
        if not target_url:
            db.add(
                WebhookEvent(
                    direction="OUTBOUND",
                    event_type=event_type,
                    request_id=request_id,
                    target_url="",
                    status="SKIPPED",
                    payload=payload,
                    error_message="Webhook URL not configured.",
                )
            )
            db.commit()
            return

        headers = {"Content-Type": "application/json"}
        if self.settings.N8N_OUTBOUND_AUTH_TOKEN:
            headers["X-MHM-Webhook-Token"] = self.settings.N8N_OUTBOUND_AUTH_TOKEN

        status_label = "FAILED"
        http_status = None
        error_msg = None

        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(target_url, json=payload, headers=headers)
                http_status = resp.status_code
                if 200 <= resp.status_code < 300:
                    status_label = "SUCCESS"
                else:
                    error_msg = f"n8n returned HTTP {resp.status_code}: {resp.text[:300]}"
        except Exception as exc:
            error_msg = str(exc)

        db.add(
            WebhookEvent(
                direction="OUTBOUND",
                event_type=event_type,
                request_id=request_id,
                target_url=target_url,
                status=status_label,
                http_status=http_status,
                payload=payload,
                error_message=error_msg,
            )
        )
        db.commit()

    def trigger_registration_submitted(
        self, db: Session, registration: MembershipRegistration
    ) -> None:
        payload = {
            "event": "REGISTRATION_SUBMITTED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_id": registration.request_id,
            "marol_file_no": registration.marol_file_no,
            "its_no": registration.its_no,
            "sector": registration.sector,
            "subsector": registration.subsector,
            "flat_floor_wing": registration.flat_floor_wing,
            "mobile_number": registration.mobile_number,
            "whatsapp_number": registration.whatsapp_number,
            "recipient_email": registration.email,
            "status": registration.status.value,
        }
        self._post_webhook(
            db=db,
            event_type="REGISTRATION_SUBMITTED",
            target_url=self.settings.N8N_WEBHOOK_REGISTRATION_SUBMITTED,
            request_id=registration.request_id,
            payload=payload,
        )

    def trigger_admin_decision(
        self,
        db: Session,
        registration: MembershipRegistration,
        decision: str,
        decision_timestamp: datetime,
        admin_reference: str,
        rejection_reason: str | None = None,
    ) -> None:
        payload: dict[str, Any] = {
            "event": "ADMIN_DECISION",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "decision": decision,
            "request_id": registration.request_id,
            "its_no": registration.its_no,
            "marol_file_no": registration.marol_file_no,
            "recipient_email": registration.email,
            "whatsapp_number": registration.whatsapp_number,
            "recipient_name": registration.applicant_name or f"Member (ITS: {registration.its_no})",
            "admin_reference": admin_reference,
            "decision_timestamp": decision_timestamp.isoformat(),
            "rejection_reason": rejection_reason,
        }
        if decision == "APPROVED":
            payload["guidelines_email"] = build_guidelines_email_payload(
                db=db,
                registration=registration,
                decision_timestamp=decision_timestamp,
            )

        self._post_webhook(
            db=db,
            event_type="ADMIN_DECISION",
            target_url=self.settings.N8N_WEBHOOK_ADMIN_DECISION,
            request_id=registration.request_id,
            payload=payload,
        )

    def trigger_receipt_submitted(
        self,
        db: Session,
        registration: MembershipRegistration,
        receipt_id: int,
        original_filename: str,
        file_size_bytes: int,
        mime_type: str,
    ) -> None:
        cfg = _get_portal_config_map(db)
        payload = {
            "event": "RECEIPT_SUBMITTED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_id": registration.request_id,
            "its_no": registration.its_no,
            "marol_file_no": registration.marol_file_no,
            "recipient_email": registration.email,
            "whatsapp_number": registration.whatsapp_number,
            "recipient_name": registration.applicant_name or f"Member (ITS: {registration.its_no})",
            "receipt_id": receipt_id,
            "original_filename": original_filename,
            "file_size_bytes": file_size_bytes,
            "mime_type": mime_type,
            "status": registration.status.value,
            "verification_team_email": cfg["contact_email"],
        }
        self._post_webhook(
            db=db,
            event_type="RECEIPT_SUBMITTED",
            target_url=self.settings.N8N_WEBHOOK_RECEIPT_SUBMITTED,
            request_id=registration.request_id,
            payload=payload,
        )

    def trigger_payment_verification(
        self,
        db: Session,
        registration: MembershipRegistration,
        verification_status: str,
        verification_reference: str,
        verification_timestamp: datetime,
        notes: str | None = None,
    ) -> None:
        payload = {
            "event": "PAYMENT_VERIFICATION",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "verification_status": verification_status,
            "verification_reference": verification_reference,
            "verification_timestamp": verification_timestamp.isoformat(),
            "notes": notes,
            "request_id": registration.request_id,
            "its_no": registration.its_no,
            "marol_file_no": registration.marol_file_no,
            "recipient_email": registration.email,
            "whatsapp_number": registration.whatsapp_number,
            "recipient_name": registration.applicant_name or f"Member (ITS: {registration.its_no})",
            "status": registration.status.value,
        }
        self._post_webhook(
            db=db,
            event_type="PAYMENT_VERIFICATION",
            target_url=self.settings.N8N_WEBHOOK_PAYMENT_VERIFICATION,
            request_id=registration.request_id,
            payload=payload,
        )
