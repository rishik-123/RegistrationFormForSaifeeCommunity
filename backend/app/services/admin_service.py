import csv
import io
import secrets
from datetime import date, datetime, time, timezone
from fastapi import HTTPException, status
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy import or_
from sqlalchemy.orm import Session
from app.integrations.receipt_handoff import dispatch_receipt_handoff
from app.models.membership import (
    AdminDecision,
    ApplicationStatus,
    MembershipRegistration,
    PaymentVerification,
    StatusAuditLog,
)
from app.schemas.membership import (
    AdminActionResponse,
    AdminApproveRequest,
    AdminReceiptUrlResponse,
    AdminRegistrationItem,
    AdminRejectRequest,
    AdminVerifyPaymentRequest,
    PaymentVerificationResponse,
    ReceiptSummary,
)
from app.services.cloudinary_service import CloudinaryReceiptService
from app.services.n8n_service import N8nWorkflowService

EXPORT_HEADERS = [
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


def _registration_to_export_row(reg: MembershipRegistration) -> list[str]:
    return [
        reg.marol_file_no,
        reg.its_no,
        reg.sector or "",
        reg.subsector or "",
        reg.flat_floor_wing,
        reg.mobile_number,
        reg.whatsapp_number,
        reg.email,
        reg.request_id,
        reg.created_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        f"Accepted ({reg.consent_timestamp.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')})"
        if reg.consent_accepted
        else "Not Accepted",
    ]


def query_registrations(
    db: Session,
    status_filter: ApplicationStatus | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    search: str | None = None,
) -> list[MembershipRegistration]:
    q = db.query(MembershipRegistration)
    if status_filter is not None:
        q = q.filter(MembershipRegistration.status == status_filter)
    if date_from is not None:
        start_dt = datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        q = q.filter(MembershipRegistration.created_at >= start_dt)
    if date_to is not None:
        end_dt = datetime.combine(date_to, time.max, tzinfo=timezone.utc)
        q = q.filter(MembershipRegistration.created_at <= end_dt)
    if search and search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                MembershipRegistration.request_id.ilike(term),
                MembershipRegistration.its_no.ilike(term),
                MembershipRegistration.marol_file_no.ilike(term),
                MembershipRegistration.email.ilike(term),
            )
        )
    return q.order_by(MembershipRegistration.created_at.desc()).all()


def to_admin_item(reg: MembershipRegistration) -> AdminRegistrationItem:
    dec = reg.admin_decision
    latest_receipt = reg.receipts[0] if reg.receipts else None
    return AdminRegistrationItem(
        request_id=reg.request_id,
        marol_file_no=reg.marol_file_no,
        its_no=reg.its_no,
        sector=reg.sector,
        subsector=reg.subsector,
        flat_floor_wing=reg.flat_floor_wing,
        mobile_number=reg.mobile_number,
        whatsapp_number=reg.whatsapp_number,
        email=reg.email,
        applicant_name=reg.applicant_name,
        consent_accepted=reg.consent_accepted,
        consent_timestamp=reg.consent_timestamp,
        status=reg.status,
        rejection_reason=dec.rejection_reason if dec else None,
        admin_reference=dec.admin_reference if dec else None,
        decision_timestamp=dec.decision_timestamp if dec else None,
        external_entry_confirmed=dec.external_entry_confirmed if dec else False,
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
    )


def generate_csv_export(rows: list[MembershipRegistration]) -> io.BytesIO:
    text_buf = io.StringIO()
    writer = csv.writer(text_buf)
    writer.writerow(EXPORT_HEADERS)
    for reg in rows:
        writer.writerow(_registration_to_export_row(reg))
    byte_buf = io.BytesIO(text_buf.getvalue().encode("utf-8-sig"))
    byte_buf.seek(0)
    return byte_buf


def generate_xlsx_export(rows: list[MembershipRegistration]) -> io.BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = "Membership Applications"
    ws.append(EXPORT_HEADERS)

    header_fill = PatternFill(start_color="4E2F26", end_color="4E2F26", fill_type="solid")
    header_font = Font(color="FAF7F2", bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    for reg in rows:
        ws.append(_registration_to_export_row(reg))

    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 42)

    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return out


def approve_registration(
    db: Session,
    request_id: str,
    admin_username: str,
    payload: AdminApproveRequest,
    n8n_service: N8nWorkflowService | None = None,
) -> AdminActionResponse:
    registration = (
        db.query(MembershipRegistration)
        .filter(MembershipRegistration.request_id == request_id.strip().upper())
        .first()
    )
    if not registration:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registration not found.")

    if registration.status != ApplicationStatus.PENDING_ADMIN_APPROVAL or registration.admin_decision is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Application cannot be approved because its current status is '{registration.status.value}'.",
        )

    now = datetime.now(timezone.utc)
    previous_status = registration.status
    registration.status = ApplicationStatus.APPROVED
    if payload.applicant_name and payload.applicant_name.strip():
        registration.applicant_name = payload.applicant_name.strip()

    db.add(
        AdminDecision(
            registration_id=registration.id,
            decision="APPROVED",
            admin_reference=admin_username,
            decision_timestamp=now,
            external_entry_confirmed=True,
            raw_payload=payload.model_dump(mode="json"),
        )
    )
    db.add(
        StatusAuditLog(
            registration_id=registration.id,
            from_status=previous_status.value,
            to_status=ApplicationStatus.APPROVED.value,
            actor_type="PORTAL_ADMIN",
            actor_reference=admin_username,
            remarks="Admin attested manual entry in existing admin platform is complete and approved application.",
        )
    )
    db.commit()
    db.refresh(registration)

    workflow = n8n_service or N8nWorkflowService()
    workflow.trigger_admin_decision(
        db=db,
        registration=registration,
        decision="APPROVED",
        decision_timestamp=now,
        admin_reference=admin_username,
    )

    return AdminActionResponse(
        request_id=registration.request_id,
        decision="APPROVED",
        new_status=registration.status,
        admin_reference=admin_username,
        decision_timestamp=now,
        external_entry_confirmed=True,
        message=f"Application {registration.request_id} approved and guidelines email triggered.",
    )


def reject_registration(
    db: Session,
    request_id: str,
    admin_username: str,
    payload: AdminRejectRequest,
    n8n_service: N8nWorkflowService | None = None,
) -> AdminActionResponse:
    registration = (
        db.query(MembershipRegistration)
        .filter(MembershipRegistration.request_id == request_id.strip().upper())
        .first()
    )
    if not registration:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registration not found.")

    if registration.status != ApplicationStatus.PENDING_ADMIN_APPROVAL or registration.admin_decision is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Application cannot be rejected because its current status is '{registration.status.value}'.",
        )

    now = datetime.now(timezone.utc)
    previous_status = registration.status
    registration.status = ApplicationStatus.REJECTED

    db.add(
        AdminDecision(
            registration_id=registration.id,
            decision="REJECTED",
            admin_reference=admin_username,
            decision_timestamp=now,
            external_entry_confirmed=False,
            rejection_reason=payload.rejection_reason,
            raw_payload=payload.model_dump(mode="json"),
        )
    )
    db.add(
        StatusAuditLog(
            registration_id=registration.id,
            from_status=previous_status.value,
            to_status=ApplicationStatus.REJECTED.value,
            actor_type="PORTAL_ADMIN",
            actor_reference=admin_username,
            remarks=payload.rejection_reason,
        )
    )
    db.commit()
    db.refresh(registration)

    workflow = n8n_service or N8nWorkflowService()
    workflow.trigger_admin_decision(
        db=db,
        registration=registration,
        decision="REJECTED",
        decision_timestamp=now,
        admin_reference=admin_username,
        rejection_reason=payload.rejection_reason,
    )

    return AdminActionResponse(
        request_id=registration.request_id,
        decision="REJECTED",
        new_status=registration.status,
        admin_reference=admin_username,
        decision_timestamp=now,
        external_entry_confirmed=False,
        message=f"Application {registration.request_id} rejected and notification email triggered.",
    )


def get_admin_receipt_signed_url(
    db: Session,
    request_id: str,
    cloudinary_service: CloudinaryReceiptService | None = None,
) -> AdminReceiptUrlResponse:
    registration = (
        db.query(MembershipRegistration)
        .filter(MembershipRegistration.request_id == request_id.strip().upper())
        .first()
    )
    if not registration:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registration not found.")

    if not registration.receipts:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No payment receipt uploaded for this application.")

    latest_receipt = registration.receipts[0]
    storage = cloudinary_service or CloudinaryReceiptService()
    signed_url = storage.generate_signed_download_url(
        public_id=latest_receipt.cloudinary_public_id,
        resource_type=latest_receipt.resource_type,
    )
    return AdminReceiptUrlResponse(
        request_id=registration.request_id,
        receipt_id=latest_receipt.id,
        original_filename=latest_receipt.original_filename,
        mime_type=latest_receipt.mime_type,
        signed_url=signed_url,
    )


def verify_payment_in_portal(
    db: Session,
    request_id: str,
    admin_username: str,
    payload: AdminVerifyPaymentRequest,
) -> PaymentVerificationResponse:
    registration = (
        db.query(MembershipRegistration)
        .filter(MembershipRegistration.request_id == request_id.strip().upper())
        .first()
    )
    if not registration:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registration not found.")

    if registration.status != ApplicationStatus.RECEIPT_SUBMITTED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Payment verification is only allowed when status is RECEIPT_SUBMITTED. "
                f"Current status: {registration.status.value}."
            ),
        )

    if payload.verification_status == "REJECTED" and (not payload.notes or len(payload.notes) < 3):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please provide a rejection reason (at least 3 characters) when rejecting a payment receipt.",
        )

    now = datetime.now(timezone.utc)
    latest_receipt = registration.receipts[0] if registration.receipts else None
    new_status = (
        ApplicationStatus.PAYMENT_VERIFIED
        if payload.verification_status == "VERIFIED"
        else ApplicationStatus.PAYMENT_REJECTED
    )
    previous_status = registration.status
    registration.status = new_status

    ver_ref = (
        payload.verification_reference.strip()
        if payload.verification_reference and payload.verification_reference.strip()
        else f"MHM-PAY-{secrets.token_hex(4).upper()}"
    )

    db.add(
        PaymentVerification(
            registration_id=registration.id,
            receipt_id=latest_receipt.id if latest_receipt else None,
            verification_status=payload.verification_status,
            verification_reference=ver_ref,
            verifier_reference=admin_username,
            verification_timestamp=now,
            notes=payload.notes,
            raw_payload=payload.model_dump(mode="json"),
        )
    )
    db.add(
        StatusAuditLog(
            registration_id=registration.id,
            from_status=previous_status.value,
            to_status=new_status.value,
            actor_type="PORTAL_ADMIN",
            actor_reference=admin_username,
            remarks=payload.notes or f"Payment {payload.verification_status.lower()} in Admin Dashboard.",
        )
    )
    db.commit()
    db.refresh(registration)

    workflow = N8nWorkflowService()
    workflow.trigger_payment_verification(
        db=db,
        registration=registration,
        verification_status=payload.verification_status,
        verification_reference=ver_ref,
        verification_timestamp=now,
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
        message=f"Payment marked as {new_status.value} (Ref: {ver_ref}).",
    )
