import hmac
from datetime import date, datetime, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import create_admin_access_token, get_current_admin
from app.models.membership import ApplicationStatus
from app.schemas.membership import (
    AdminActionResponse,
    AdminApproveRequest,
    AdminLoginRequest,
    AdminLoginResponse,
    AdminReceiptUrlResponse,
    AdminRegistrationListResponse,
    AdminRejectRequest,
    AdminVerifyPaymentRequest,
    PaymentVerificationResponse,
)
from app.services.admin_service import (
    approve_registration,
    generate_csv_export,
    generate_xlsx_export,
    get_admin_receipt_signed_url,
    query_registrations,
    reject_registration,
    to_admin_item,
    verify_payment_in_portal,
)

router = APIRouter(prefix="/admin", tags=["Admin Portal"])


@router.post("/login", response_model=AdminLoginResponse)
def admin_login(payload: AdminLoginRequest):
    settings = get_settings()
    valid_user = hmac.compare_digest(payload.username.strip(), settings.ADMIN_PORTAL_USERNAME)
    valid_pass = hmac.compare_digest(payload.password, settings.ADMIN_PORTAL_PASSWORD)
    if not (valid_user and valid_pass):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid administrator username or password.",
        )
    token, expires_in = create_admin_access_token(settings.ADMIN_PORTAL_USERNAME)
    return AdminLoginResponse(
        access_token=token,
        expires_in=expires_in,
        username=settings.ADMIN_PORTAL_USERNAME,
    )


@router.get("/me")
def admin_me(admin_username: str = Depends(get_current_admin)):
    return {"username": admin_username, "role": "admin"}


@router.get("/registrations", response_model=AdminRegistrationListResponse)
def list_admin_registrations(
    status_filter: ApplicationStatus | None = Query(default=None, alias="status"),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: str = Depends(get_current_admin),
):
    rows = query_registrations(
        db=db,
        status_filter=status_filter,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )
    return AdminRegistrationListResponse(
        total=len(rows),
        items=[to_admin_item(r) for r in rows],
    )


@router.get("/registrations/export")
def export_admin_registrations(
    format: Literal["csv", "xlsx"] = Query(default="xlsx"),
    status_filter: ApplicationStatus | None = Query(default=None, alias="status"),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: str = Depends(get_current_admin),
):
    rows = query_registrations(
        db=db,
        status_filter=status_filter,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    if format == "csv":
        stream = generate_csv_export(rows)
        return StreamingResponse(
            stream,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="mhm_registrations_{stamp}.csv"'},
        )

    stream = generate_xlsx_export(rows)
    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="mhm_registrations_{stamp}.xlsx"'},
    )


@router.post("/registrations/{request_id}/approve", response_model=AdminActionResponse)
def admin_approve_registration(
    request_id: str,
    payload: AdminApproveRequest,
    db: Session = Depends(get_db),
    admin_username: str = Depends(get_current_admin),
):
    return approve_registration(
        db=db,
        request_id=request_id,
        admin_username=admin_username,
        payload=payload,
    )


@router.post("/registrations/{request_id}/reject", response_model=AdminActionResponse)
def admin_reject_registration(
    request_id: str,
    payload: AdminRejectRequest,
    db: Session = Depends(get_db),
    admin_username: str = Depends(get_current_admin),
):
    return reject_registration(
        db=db,
        request_id=request_id,
        admin_username=admin_username,
        payload=payload,
    )


@router.get("/registrations/{request_id}/receipt-url", response_model=AdminReceiptUrlResponse)
def admin_get_receipt_url(
    request_id: str,
    db: Session = Depends(get_db),
    _: str = Depends(get_current_admin),
):
    return get_admin_receipt_signed_url(db=db, request_id=request_id)


@router.post("/registrations/{request_id}/verify-payment", response_model=PaymentVerificationResponse)
def admin_verify_payment(
    request_id: str,
    payload: AdminVerifyPaymentRequest,
    db: Session = Depends(get_db),
    admin_username: str = Depends(get_current_admin),
):
    return verify_payment_in_portal(
        db=db,
        request_id=request_id,
        admin_username=admin_username,
        payload=payload,
    )
