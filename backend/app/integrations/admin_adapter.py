from abc import ABC, abstractmethod
from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.models.membership import (
    AdminDecision,
    ApplicationStatus,
    MembershipRegistration,
    StatusAuditLog,
    WebhookEvent,
)
from app.schemas.membership import AdminDecisionRequest, AdminDecisionResponse
from app.services.n8n_service import N8nWorkflowService


class BaseAdminIntegrationAdapter(ABC):
    """Adapter contract for receiving approval/rejection decisions from the external admin portal."""

    @abstractmethod
    def process_decision(
        self, db: Session, payload: AdminDecisionRequest
    ) -> AdminDecisionResponse:
        raise NotImplementedError


class WebhookAdminDecisionAdapter(BaseAdminIntegrationAdapter):
    def __init__(self, n8n_service: N8nWorkflowService | None = None) -> None:
        self.n8n_service = n8n_service or N8nWorkflowService()

    def process_decision(
        self, db: Session, payload: AdminDecisionRequest
    ) -> AdminDecisionResponse:
        now = datetime.now(timezone.utc)

        # 1. Duplicate webhook / idempotency protection
        if payload.event_id:
            existing_event = (
                db.query(AdminDecision)
                .filter(AdminDecision.external_event_id == payload.event_id)
                .first()
            )
            if existing_event:
                reg = existing_event.registration
                return AdminDecisionResponse(
                    request_id=reg.request_id,
                    decision=existing_event.decision,
                    new_status=reg.status,
                    processed_at=existing_event.created_at,
                    duplicate=True,
                    message="Duplicate admin decision event ignored (idempotent).",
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
        if registration.status != ApplicationStatus.PENDING_ADMIN_APPROVAL:
            # If the exact same decision was already recorded, treat as idempotent duplicate
            if registration.admin_decision and registration.admin_decision.decision == payload.decision:
                return AdminDecisionResponse(
                    request_id=registration.request_id,
                    decision=registration.admin_decision.decision,
                    new_status=registration.status,
                    processed_at=registration.admin_decision.created_at,
                    duplicate=True,
                    message="Admin decision was already processed for this request.",
                )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Cannot apply admin decision when application status is "
                    f"'{registration.status.value}'. Expected 'PENDING_ADMIN_APPROVAL'."
                ),
            )

        # 4. Apply decision
        new_status = (
            ApplicationStatus.APPROVED
            if payload.decision == "APPROVED"
            else ApplicationStatus.REJECTED
        )
        previous_status = registration.status
        registration.status = new_status
        if payload.applicant_name:
            registration.applicant_name = payload.applicant_name.strip()

        decision_record = AdminDecision(
            registration_id=registration.id,
            decision=payload.decision,
            admin_reference=payload.admin_reference,
            decision_timestamp=payload.decision_timestamp,
            rejection_reason=payload.rejection_reason,
            external_event_id=payload.event_id,
            raw_payload=payload.model_dump(mode="json"),
        )
        db.add(decision_record)

        db.add(
            StatusAuditLog(
                registration_id=registration.id,
                from_status=previous_status.value,
                to_status=new_status.value,
                actor_type="ADMIN_INTEGRATION",
                actor_reference=payload.admin_reference,
                remarks=payload.rejection_reason or f"Admin decision: {payload.decision}",
            )
        )

        db.add(
            WebhookEvent(
                direction="INBOUND",
                event_type="ADMIN_DECISION",
                idempotency_key=payload.event_id,
                request_id=registration.request_id,
                status="SUCCESS",
                http_status=200,
                payload=payload.model_dump(mode="json"),
            )
        )

        db.commit()
        db.refresh(registration)

        # 5. Trigger n8n email automation
        self.n8n_service.trigger_admin_decision(
            db=db,
            registration=registration,
            decision=payload.decision,
            decision_timestamp=payload.decision_timestamp,
            admin_reference=payload.admin_reference,
            rejection_reason=payload.rejection_reason,
        )

        return AdminDecisionResponse(
            request_id=registration.request_id,
            decision=payload.decision,
            new_status=new_status,
            processed_at=now,
            duplicate=False,
            message=f"Application {payload.request_id} marked as {new_status.value}.",
        )
