from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import rate_limit_lookup, rate_limit_public
from app.models.membership import ApplicationStatus
from app.schemas.membership import (
    ApplicationLookupRequest,
    ApplicationStatusResponse,
    AuditLogItem,
    CONSENT_STATEMENT,
    PortalPublicConfigResponse,
    ReceiptSummary,
    ReceiptUploadResponse,
    RegistrationCreateRequest,
    RegistrationCreateResponse,
)
from app.services.n8n_service import _get_portal_config_map
from app.services.registration_service import (
    build_whatsapp_click_to_chat_url,
    create_registration,
    lookup_registration,
    submit_payment_receipt,
)

router = APIRouter(tags=["Membership Portal"])


@router.get("/portal-config", response_model=PortalPublicConfigResponse)
def get_portal_public_config(db: Session = Depends(get_db)):
    settings = get_settings()
    cfg = _get_portal_config_map(db)
    return PortalPublicConfigResponse(
        portal_name=settings.APP_NAME,
        whatsapp_number=settings.PORTAL_WHATSAPP_NUMBER,
        consent_statement=CONSENT_STATEMENT,
        max_receipt_file_size_mb=settings.MAX_RECEIPT_FILE_SIZE_MB,
        allowed_receipt_types=["JPEG", "PNG", "WEBP", "PDF"],
        ijaamat_url=cfg["ijaamat_url"],
        contact_email=cfg["contact_email"],
        contact_phone=cfg["contact_phone"],
        venue=cfg["venue"],
        library_timings=cfg["library_timings"],
    )


@router.post(
    "/registrations",
    response_model=RegistrationCreateResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_public)],
)
def register_membership(
    payload: RegistrationCreateRequest,
    db: Session = Depends(get_db),
):
    registration = create_registration(db, payload)
    wa_msg = (
        f"Salaam-e-Jameel, I have submitted my Maktabat Hamidiyah – Marol membership "
        f"registration. Request ID: {registration.request_id}, ITS No: {registration.its_no}, "
        f"Marol File No: {registration.marol_file_no}."
    )
    return RegistrationCreateResponse(
        request_id=registration.request_id,
        status=registration.status,
        marol_file_no=registration.marol_file_no,
        its_no=registration.its_no,
        email=registration.email,
        consent_timestamp=registration.consent_timestamp,
        created_at=registration.created_at,
        whatsapp_click_to_chat_url=build_whatsapp_click_to_chat_url(wa_msg),
        message="Registration submitted successfully and is pending admin approval.",
    )


@router.post(
    "/registrations/lookup",
    response_model=ApplicationStatusResponse,
    dependencies=[Depends(rate_limit_lookup)],
)
def check_application_status(
    payload: ApplicationLookupRequest,
    db: Session = Depends(get_db),
):
    reg = lookup_registration(db, payload.request_id, payload.its_no)
    latest_receipt = reg.receipts[0] if reg.receipts else None
    rejection_reason = reg.admin_decision.rejection_reason if reg.admin_decision else None
    if reg.status == ApplicationStatus.PAYMENT_REJECTED and reg.payment_verifications:
        rejection_reason = reg.payment_verifications[0].notes or rejection_reason

    wa_msg = (
        f"Salaam-e-Jameel, I am enquiring about my Maktabat Hamidiyah – Marol "
        f"membership application. Request ID: {reg.request_id}, ITS No: {reg.its_no}, "
        f"Current Status: {reg.status.value}."
    )

    return ApplicationStatusResponse(
        request_id=reg.request_id,
        marol_file_no=reg.marol_file_no,
        its_no=reg.its_no,
        sector=reg.sector,
        subsector=reg.subsector,
        flat_floor_wing=reg.flat_floor_wing,
        email=reg.email,
        applicant_name=reg.applicant_name,
        status=reg.status,
        can_upload_receipt=reg.status
        in {ApplicationStatus.APPROVED, ApplicationStatus.PAYMENT_REJECTED},
        rejection_reason=rejection_reason,
        latest_receipt=ReceiptSummary(
            id=latest_receipt.id,
            original_filename=latest_receipt.original_filename,
            mime_type=latest_receipt.mime_type,
            file_size_bytes=latest_receipt.file_size_bytes,
            uploaded_at=latest_receipt.uploaded_at,
        )
        if latest_receipt
        else None,
        created_at=reg.created_at,
        updated_at=reg.updated_at,
        audit_history=[
            AuditLogItem(
                from_status=log.from_status,
                to_status=log.to_status,
                actor_type=log.actor_type,
                remarks=log.remarks,
                created_at=log.created_at,
            )
            for log in reg.audit_logs
        ],
        whatsapp_click_to_chat_url=build_whatsapp_click_to_chat_url(wa_msg),
    )


@router.post(
    "/registrations/{request_id}/receipt",
    response_model=ReceiptUploadResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_public)],
)
async def upload_payment_receipt(
    request_id: str,
    its_no: str = Form(..., min_length=8, max_length=8),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    registration, receipt = await submit_payment_receipt(
        db=db,
        request_id=request_id,
        its_no=its_no,
        file=file,
    )
    return ReceiptUploadResponse(
        request_id=registration.request_id,
        status=registration.status,
        receipt_id=receipt.id,
        original_filename=receipt.original_filename,
        file_size_bytes=receipt.file_size_bytes,
        mime_type=receipt.mime_type,
        uploaded_at=receipt.uploaded_at,
        message=(
            "Payment receipt submitted successfully. It is now pending verification "
            "by the authorised payment verification team."
        ),
    )
