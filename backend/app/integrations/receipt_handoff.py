from datetime import datetime, timezone
from typing import Any
import httpx
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.models.membership import (
    ApplicationStatus,
    MembershipRegistration,
    WebhookEvent,
)
from app.schemas.membership import ReceiptHandoffPayload


def build_receipt_handoff_payload(
    db: Session, request_id: str
) -> ReceiptHandoffPayload:
    registration = (
        db.query(MembershipRegistration)
        .filter(MembershipRegistration.request_id == request_id.strip().upper())
        .first()
    )
    if not registration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Registration '{request_id}' not found.",
        )

    if registration.status != ApplicationStatus.PAYMENT_VERIFIED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Receipt handoff is only available for PAYMENT_VERIFIED applications. "
                f"Current status: {registration.status.value}."
            ),
        )

    latest_verification = next(
        (v for v in registration.payment_verifications if v.verification_status == "VERIFIED"),
        None,
    )
    latest_receipt = registration.receipts[0] if registration.receipts else None

    if not latest_verification or not latest_receipt:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Verified payment record or receipt metadata is missing.",
        )

    return ReceiptHandoffPayload(
        request_id=registration.request_id,
        marol_file_no=registration.marol_file_no,
        its_no=registration.its_no,
        applicant_name=registration.applicant_name,
        sector=registration.sector,
        subsector=registration.subsector,
        flat_floor_wing=registration.flat_floor_wing,
        email=registration.email,
        mobile_number=registration.mobile_number,
        whatsapp_number=registration.whatsapp_number,
        status=registration.status,
        verification_reference=latest_verification.verification_reference,
        verification_timestamp=latest_verification.verification_timestamp,
        receipt_reference_id=latest_receipt.id,
        receipt_cloudinary_public_id=latest_receipt.cloudinary_public_id,
        handoff_generated_at=datetime.now(timezone.utc),
    )


def dispatch_receipt_handoff(db: Session, request_id: str) -> dict[str, Any]:
    """
    Push confirmed-booking data to the external receipt-generation team if configured.
    Does NOT generate any receipt in this portal.
    """
    settings = get_settings()
    payload = build_receipt_handoff_payload(db, request_id)
    payload_dict = payload.model_dump(mode="json")

    if not settings.RECEIPT_HANDOFF_WEBHOOK_URL:
        db.add(
            WebhookEvent(
                direction="OUTBOUND",
                event_type="RECEIPT_HANDOFF",
                request_id=payload.request_id,
                target_url="",
                status="SKIPPED",
                payload=payload_dict,
                error_message="RECEIPT_HANDOFF_WEBHOOK_URL not configured; available via pull API.",
            )
        )
        db.commit()
        return {"dispatched": False, "payload": payload_dict}

    headers = {"Content-Type": "application/json"}
    if settings.RECEIPT_HANDOFF_API_KEY:
        headers["X-API-Key"] = settings.RECEIPT_HANDOFF_API_KEY

    status_label = "FAILED"
    http_status = None
    error_msg = None
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(settings.RECEIPT_HANDOFF_WEBHOOK_URL, json=payload_dict, headers=headers)
            http_status = resp.status_code
            if 200 <= resp.status_code < 300:
                status_label = "SUCCESS"
            else:
                error_msg = f"Receipt team returned HTTP {resp.status_code}"
    except Exception as exc:
        error_msg = str(exc)

    db.add(
        WebhookEvent(
            direction="OUTBOUND",
            event_type="RECEIPT_HANDOFF",
            request_id=payload.request_id,
            target_url=settings.RECEIPT_HANDOFF_WEBHOOK_URL,
            status=status_label,
            http_status=http_status,
            payload=payload_dict,
            error_message=error_msg,
        )
    )
    db.commit()
    return {"dispatched": status_label == "SUCCESS", "payload": payload_dict}
