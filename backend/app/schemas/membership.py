import re
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field, field_validator
from app.models.membership import ApplicationStatus

CONSENT_STATEMENT = (
    "I have provided accurate information and agree to abide by the applicable "
    "rules, regulations and membership guidelines of Maktabat Hamidiyah – Marol."
)

PHONE_RE = re.compile(r"^\+?[0-9]{10,15}$")
ITS_RE = re.compile(r"^[0-9]{8}$")
ALPHANUM_REF_RE = re.compile(r"^[A-Za-z0-9\-_/ ]{2,64}$")


def _normalize_phone(value: str) -> str:
    cleaned = re.sub(r"[\s\-()]", "", value.strip())
    if not PHONE_RE.match(cleaned):
        raise ValueError("Must be a valid phone number with 10 to 15 digits (optional leading +).")
    return cleaned


class RegistrationCreateRequest(BaseModel):
    marol_file_no: str = Field(..., min_length=2, max_length=64)
    its_no: str = Field(..., min_length=8, max_length=8)
    sector: str | None = Field(default=None, max_length=100)
    subsector: str | None = Field(default=None, max_length=100)
    flat_floor_wing: str = Field(..., min_length=2, max_length=150)
    mobile_number: str = Field(..., min_length=10, max_length=20)
    whatsapp_number: str = Field(..., min_length=10, max_length=20)
    email: EmailStr
    consent_accepted: bool

    @field_validator("marol_file_no")
    @classmethod
    def validate_marol_file_no(cls, v: str) -> str:
        val = v.strip().upper()
        if not ALPHANUM_REF_RE.match(val):
            raise ValueError("Marol File No may only contain letters, numbers, spaces, hyphens, or slashes.")
        return val

    @field_validator("its_no")
    @classmethod
    def validate_its_no(cls, v: str) -> str:
        val = v.strip()
        if not ITS_RE.match(val):
            raise ValueError("ITS No must be an 8-digit number.")
        return val

    @field_validator("sector", "subsector")
    @classmethod
    def strip_optional_text(cls, v: str | None) -> str | None:
        if v is None:
            return None
        val = v.strip()
        return val or None

    @field_validator("flat_floor_wing")
    @classmethod
    def strip_text(cls, v: str) -> str:
        val = v.strip()
        if not val:
            raise ValueError("Field cannot be blank.")
        return val

    @field_validator("mobile_number", "whatsapp_number")
    @classmethod
    def validate_phones(cls, v: str) -> str:
        return _normalize_phone(v)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()

    @field_validator("consent_accepted")
    @classmethod
    def must_accept_consent(cls, v: bool) -> bool:
        if v is not True:
            raise ValueError("You must accept the membership consent declaration to submit.")
        return v


class RegistrationCreateResponse(BaseModel):
    request_id: str
    status: ApplicationStatus
    marol_file_no: str
    its_no: str
    email: str
    consent_timestamp: datetime
    created_at: datetime
    whatsapp_click_to_chat_url: str
    message: str


class ApplicationLookupRequest(BaseModel):
    request_id: str = Field(..., min_length=6, max_length=32)
    its_no: str = Field(..., min_length=8, max_length=8)

    @field_validator("request_id")
    @classmethod
    def normalize_req_id(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("its_no")
    @classmethod
    def validate_its(cls, v: str) -> str:
        val = v.strip()
        if not ITS_RE.match(val):
            raise ValueError("ITS No must be an 8-digit number.")
        return val


class AuditLogItem(BaseModel):
    from_status: str | None
    to_status: str
    actor_type: str
    remarks: str | None
    created_at: datetime


class ReceiptSummary(BaseModel):
    id: int
    original_filename: str
    mime_type: str
    file_size_bytes: int
    uploaded_at: datetime


class ApplicationStatusResponse(BaseModel):
    request_id: str
    marol_file_no: str
    its_no: str
    sector: str | None = None
    subsector: str | None = None
    flat_floor_wing: str
    email: str
    applicant_name: str | None
    status: ApplicationStatus
    can_upload_receipt: bool
    rejection_reason: str | None = None
    latest_receipt: ReceiptSummary | None = None
    created_at: datetime
    updated_at: datetime
    audit_history: list[AuditLogItem]
    whatsapp_click_to_chat_url: str


class ReceiptUploadResponse(BaseModel):
    request_id: str
    status: ApplicationStatus
    receipt_id: int
    original_filename: str
    file_size_bytes: int
    mime_type: str
    uploaded_at: datetime
    message: str


class AdminLoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1, max_length=200)


class AdminLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    username: str


class AdminApproveRequest(BaseModel):
    external_entry_confirmed: bool
    applicant_name: str | None = Field(default=None, max_length=200)

    @field_validator("external_entry_confirmed")
    @classmethod
    def must_confirm_external_entry(cls, v: bool) -> bool:
        if v is not True:
            raise ValueError(
                "You must confirm that the applicant's details have been manually entered into the existing admin platform."
            )
        return v


class AdminRejectRequest(BaseModel):
    rejection_reason: str = Field(..., min_length=3, max_length=1000)

    @field_validator("rejection_reason")
    @classmethod
    def strip_reason(cls, v: str) -> str:
        val = v.strip()
        if len(val) < 3:
            raise ValueError("A rejection reason of at least 3 characters is required.")
        return val


class AdminActionResponse(BaseModel):
    request_id: str
    decision: str
    new_status: ApplicationStatus
    admin_reference: str
    decision_timestamp: datetime
    external_entry_confirmed: bool = False
    message: str


class AdminVerifyPaymentRequest(BaseModel):
    verification_status: Literal["VERIFIED", "REJECTED"]
    verification_reference: str | None = Field(default=None, max_length=128)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, v: str | None) -> str | None:
        return v.strip() if v else None


class AdminReceiptUrlResponse(BaseModel):
    request_id: str
    receipt_id: int
    original_filename: str
    mime_type: str
    signed_url: str


class AdminRegistrationItem(BaseModel):
    request_id: str
    marol_file_no: str
    its_no: str
    sector: str | None = None
    subsector: str | None = None
    flat_floor_wing: str
    mobile_number: str
    whatsapp_number: str
    email: str
    applicant_name: str | None
    consent_accepted: bool
    consent_timestamp: datetime
    status: ApplicationStatus
    rejection_reason: str | None = None
    admin_reference: str | None = None
    decision_timestamp: datetime | None = None
    external_entry_confirmed: bool = False
    latest_receipt: ReceiptSummary | None = None
    created_at: datetime
    updated_at: datetime


class AdminRegistrationListResponse(BaseModel):
    total: int
    items: list[AdminRegistrationItem]


class PaymentVerificationRequest(BaseModel):
    request_id: str = Field(..., min_length=6, max_length=32)
    verification_status: Literal["VERIFIED", "REJECTED"]
    verification_reference: str = Field(..., min_length=2, max_length=128)
    verification_timestamp: datetime
    verifier_reference: str | None = Field(default=None, max_length=128)
    notes: str | None = Field(default=None, max_length=1000)
    event_id: str | None = Field(default=None, max_length=128)

    @field_validator("request_id")
    @classmethod
    def normalize_req_id(cls, v: str) -> str:
        return v.strip().upper()


class PaymentVerificationResponse(BaseModel):
    request_id: str
    verification_status: str
    new_status: ApplicationStatus
    processed_at: datetime
    duplicate: bool = False
    receipt_handoff_ready: bool
    message: str


class ReceiptHandoffPayload(BaseModel):
    request_id: str
    marol_file_no: str
    its_no: str
    applicant_name: str | None
    sector: str | None = None
    subsector: str | None = None
    flat_floor_wing: str
    email: str
    mobile_number: str
    whatsapp_number: str
    status: ApplicationStatus
    verification_reference: str
    verification_timestamp: datetime
    receipt_reference_id: int
    receipt_cloudinary_public_id: str
    handoff_generated_at: datetime


class PortalPublicConfigResponse(BaseModel):
    portal_name: str
    whatsapp_number: str
    consent_statement: str
    max_receipt_file_size_mb: int
    allowed_receipt_types: list[str]
    ijaamat_url: str
    contact_email: str
    contact_phone: str
    venue: str
    library_timings: str
