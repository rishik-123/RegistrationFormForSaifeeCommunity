from abc import ABC, abstractmethod
from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.integrations.receipt_handoff import dispatch_receipt_handoff
from app.models.membership import (
    ApplicationStatus,
    MembershipRegistration,
    PaymentVerification,
    StatusAuditLog,
    WebhookEvent,
)
from app.schemas.membership import (
    PaymentVerificationRequest,
    PaymentVerificationResponse,
)
from app.services.n8n_service import N8nWorkflowService


class BasePaymentVerificationAdapter(ABC):
    """Adapter contract for receiving payment verification results from the external verification team."""

    @abstractmethod
    def process_verification(
        self, db: Session, payload: PaymentVerificationRequest
    ) -> PaymentVerificationResponse:
        raise NotImplementedError


class WebhookPaymentVerificationAdapter(BasePaymentVerificationAdapter):
    def process_verification(
        self, db: Session, payload: PaymentVerificationRequest
    ) -> PaymentVerificationResponse:
        now = datetime.now(timezone.utc)

        # 1. Duplicate protection via event_id or verification_reference
        existing = None
        if payload.event_id:
            existing = (
                db.query(PaymentVerification)
                .filter(PaymentVerification.external_event_id == payload.event_id)
                .first()
            )
        if not existing:
            existing = (
                db.query(PaymentVerification)
                .filter(PaymentVerification.verification_reference == payload.verification_reference)
                .first()
            )

        if existing:
            reg = existing.registration
            return PaymentVerificationResponse(
                request_id=reg.request_id,
                verification_status=existing.verification_status,
                new_status=reg.status,
                processed_at=existing.created_at,
                duplicate=True,
                receipt_handoff_ready=reg.status == ApplicationStatus.PAYMENT_VERIFIED,
                message="Duplicate payment verification event ignored (idempotent).",
            )

        # 2. Locate registration
        registration = (
            db.query(MembershipRegistration)
            .filter(MembershipRegistration.request_id == payload.request_id)
            .first()
        )
        if not registration:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Registration '{payload.request_id}' not found.",
            )

        # 3. Validate current status
        if registration.status != ApplicationStatus.RECEIPT_SUBMITTED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Cannot process payment verification when status is "
                    f"'{registration.status.value}'. Expected 'RECEIPT_SUBMITTED'."
                ),
            )

        latest_receipt = registration.receipts[0] if registration.receipts else None
        new_status = (
            ApplicationStatus.PAYMENT_VERIFIED
            if payload.verification_status == "VERIFIED"
            else ApplicationStatus.PAYMENT_REJECTED
        )
        previous_status = registration.status
        registration.status = new_status

        verification_record = PaymentVerification(
            registration_id=registration.id,
            receipt_id=latest_receipt.id if latest_receipt else None,
            verification_status=payload.verification_status,
            verification_reference=payload.verification_reference,
            verifier_reference=payload.verifier_reference,
            verification_timestamp=payload.verification_timestamp,
            notes=payload.notes,
            external_event_id=payload.event_id,
            raw_payload=payload.model_dump(mode="json"),
        )
        db.add(verification_record)

        db.add(
            StatusAuditLog(
                registration_id=registration.id,
                from_status=previous_status.value,
                to_status=new_status.value,
                actor_type="PAYMENT_INTEGRATION",
                actor_reference=payload.verifier_reference or payload.verification_reference,
                remarks=payload.notes or f"Payment verification: {payload.verification_status}",
            )
        )

        db.add(
            WebhookEvent(
                direction="INBOUND",
                event_type="PAYMENT_VERIFICATION",
                idempotency_key=payload.event_id or payload.verification_reference,
                request_id=registration.request_id,
                status="SUCCESS",
                http_status=200,
                payload=payload.model_dump(mode="json"),
            )
        )

        db.commit()
        db.refresh(registration)

        N8nWorkflowService().trigger_payment_verification(
            db=db,
            registration=registration,
            verification_status=payload.verification_status,
            verification_reference=payload.verification_reference,
            verification_timestamp=payload.verification_timestamp,
            notes=payload.notes,
        )

        handoff_ready = new_status == ApplicationStatus.PAYMENT_VERIFIED
        if handoff_ready:
            dispatch_receipt_handoff(db, registration.request_id)

        return PaymentVerificationResponse(
            request_id=registration.request_id,
            verification_status=payload.verification_status,
            new_status=new_status,
            processed_at=now,
            duplicate=False,
            receipt_handoff_ready=handoff_ready,
            message=f"Payment verification recorded: {new_status.value}.",
        )
