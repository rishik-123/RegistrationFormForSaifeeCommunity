from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import verify_integration_auth
from app.integrations.admin_adapter import WebhookAdminDecisionAdapter
from app.integrations.payment_adapter import WebhookPaymentVerificationAdapter
from app.integrations.receipt_handoff import build_receipt_handoff_payload
from app.schemas.membership import (
    AdminDecisionRequest,
    AdminDecisionResponse,
    PaymentVerificationRequest,
    PaymentVerificationResponse,
    ReceiptHandoffPayload,
)

router = APIRouter(prefix="/integrations", tags=["External Integrations"])


@router.post("/admin-decision", response_model=AdminDecisionResponse)
async def receive_admin_decision(
    request: Request,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    x_signature: str | None = Header(default=None, alias="X-Signature"),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    raw_body = await request.body()
    verify_integration_auth(
        raw_body=raw_body,
        expected_api_key=settings.ADMIN_INTEGRATION_API_KEY,
        expected_hmac_secret=settings.ADMIN_INTEGRATION_HMAC_SECRET,
        x_api_key=x_api_key,
        x_signature=x_signature,
    )
    try:
        payload = AdminDecisionRequest.model_validate_json(raw_body)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid admin decision payload: {exc}",
        ) from exc

    adapter = WebhookAdminDecisionAdapter()
    return adapter.process_decision(db, payload)


@router.post("/payment-verification", response_model=PaymentVerificationResponse)
async def receive_payment_verification(
    request: Request,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    x_signature: str | None = Header(default=None, alias="X-Signature"),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    raw_body = await request.body()
    verify_integration_auth(
        raw_body=raw_body,
        expected_api_key=settings.PAYMENT_VERIFICATION_API_KEY,
        expected_hmac_secret=settings.PAYMENT_VERIFICATION_HMAC_SECRET,
        x_api_key=x_api_key,
        x_signature=x_signature,
    )
    try:
        payload = PaymentVerificationRequest.model_validate_json(raw_body)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid payment verification payload: {exc}",
        ) from exc

    adapter = WebhookPaymentVerificationAdapter()
    return adapter.process_verification(db, payload)


@router.get("/receipt-handoff/{request_id}", response_model=ReceiptHandoffPayload)
async def get_receipt_handoff(
    request_id: str,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    verify_integration_auth(
        raw_body=b"",
        expected_api_key=settings.RECEIPT_HANDOFF_API_KEY,
        expected_hmac_secret="",
        x_api_key=x_api_key,
        x_signature=None,
    )
    return build_receipt_handoff_payload(db, request_id)
