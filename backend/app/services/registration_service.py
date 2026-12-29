from datetime import datetime, timezone
from urllib.parse import quote
from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.security import generate_request_id
from app.models.membership import (
    ApplicationStatus,
    MembershipRegistration,
    PaymentReceipt,
    StatusAuditLog,
)
from app.schemas.membership import (
    CONSENT_STATEMENT,
    RegistrationCreateRequest,
)
from app.services.cloudinary_service import CloudinaryReceiptService
from app.services.n8n_service import N8nWorkflowService


def build_whatsapp_click_to_chat_url(message: str) -> str:
    settings = get_settings()
    phone = "".join(ch for ch in settings.PORTAL_WHATSAPP_NUMBER if ch.isdigit())
    return f"https://wa.me/{phone}?text={quote(message)}"


def create_registration(
    db: Session,
    payload: RegistrationCreateRequest,
    n8n_service: N8nWorkflowService | None = None,
) -> MembershipRegistration:
    # Prevent duplicate active registrations for the same ITS No or Marol File No
    existing = (
        db.query(MembershipRegistration)
        .filter(
            MembershipRegistration.its_no == payload.its_no,
            MembershipRegistration.marol_file_no == payload.marol_file_no,
            MembershipRegistration.status != ApplicationStatus.REJECTED,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"An active membership application already exists for ITS No {payload.its_no} "
                f"and Marol File No {payload.marol_file_no} (Request ID: {existing.request_id})."
            ),
        )

    now = datetime.now(timezone.utc)
    request_id = generate_request_id()
    while db.query(MembershipRegistration).filter(MembershipRegistration.request_id == request_id).first():
        request_id = generate_request_id()

    registration = MembershipRegistration(
        request_id=request_id,
        marol_file_no=payload.marol_file_no,
        its_no=payload.its_no,
        sector=payload.sector,
        subsector=payload.subsector,
        flat_floor_wing=payload.flat_floor_wing,
        mobile_number=payload.mobile_number,
        whatsapp_number=payload.whatsapp_number,
        email=payload.email,
        consent_accepted=True,
        consent_statement=CONSENT_STATEMENT,
        consent_timestamp=now,
        status=ApplicationStatus.PENDING_ADMIN_APPROVAL,
    )
    db.add(registration)
    db.flush()

    db.add(
        StatusAuditLog(
            registration_id=registration.id,
            from_status=None,
            to_status=ApplicationStatus.PENDING_ADMIN_APPROVAL.value,
            actor_type="APPLICANT",
            actor_reference=payload.its_no,
            remarks="Membership registration submitted with consent accepted.",
        )
    )
    db.commit()
    db.refresh(registration)

    workflow = n8n_service or N8nWorkflowService()
    workflow.trigger_registration_submitted(db, registration)

    return registration


def lookup_registration(db: Session, request_id: str, its_no: str) -> MembershipRegistration:
    """Secure lookup requiring both Request ID and matching ITS No to prevent IDOR."""
    registration = (
        db.query(MembershipRegistration)
        .filter(
            MembershipRegistration.request_id == request_id.strip().upper(),
            MembershipRegistration.its_no == its_no.strip(),
        )
        .first()
    )
    if not registration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No matching membership application found for the provided Request ID and ITS Number.",
        )
    return registration


async def submit_payment_receipt(
    db: Session,
    request_id: str,
    its_no: str,
    file: UploadFile,
    cloudinary_service: CloudinaryReceiptService | None = None,
    n8n_service: N8nWorkflowService | None = None,
) -> tuple[MembershipRegistration, PaymentReceipt]:
    registration = lookup_registration(db, request_id, its_no)

    allowed_statuses = {ApplicationStatus.APPROVED, ApplicationStatus.PAYMENT_REJECTED}
    if registration.status not in allowed_statuses:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Receipt upload is only permitted when status is APPROVED or PAYMENT_REJECTED. "
                f"Current status: {registration.status.value}."
            ),
        )

    storage = cloudinary_service or CloudinaryReceiptService()
    uploaded = await storage.validate_and_upload(file, registration.request_id)

    previous_status = registration.status
    receipt = PaymentReceipt(
        registration_id=registration.id,
        cloudinary_public_id=uploaded.public_id,
        cloudinary_asset_id=uploaded.asset_id,
        cloudinary_version=uploaded.version,
        resource_type=uploaded.resource_type,
        file_format=uploaded.file_format,
        original_filename=uploaded.original_filename,
        mime_type=uploaded.mime_type,
        file_size_bytes=uploaded.file_size_bytes,
        is_authenticated_asset=True,
    )
    db.add(receipt)
    registration.status = ApplicationStatus.RECEIPT_SUBMITTED
    db.flush()

    db.add(
        StatusAuditLog(
            registration_id=registration.id,
            from_status=previous_status.value,
            to_status=ApplicationStatus.RECEIPT_SUBMITTED.value,
            actor_type="APPLICANT",
            actor_reference=registration.its_no,
            remarks=f"Payment receipt uploaded ({uploaded.original_filename}). Pending verification.",
        )
    )
    db.commit()
    db.refresh(registration)
    db.refresh(receipt)

    workflow = n8n_service or N8nWorkflowService()
    workflow.trigger_receipt_submitted(
        db=db,
        registration=registration,
        receipt_id=receipt.id,
        original_filename=receipt.original_filename,
        file_size_bytes=receipt.file_size_bytes,
        mime_type=receipt.mime_type,
    )

    return registration, receipt
