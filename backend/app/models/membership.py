from enum import Enum
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ApplicationStatus(str, Enum):
    PENDING_ADMIN_APPROVAL = "PENDING_ADMIN_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    RECEIPT_SUBMITTED = "RECEIPT_SUBMITTED"
    PAYMENT_VERIFIED = "PAYMENT_VERIFIED"
    PAYMENT_REJECTED = "PAYMENT_REJECTED"


class MembershipRegistration(Base):
    __tablename__ = "membership_registrations"
    __table_args__ = (
        CheckConstraint("consent_accepted = true", name="ck_consent_must_be_accepted"),
        Index("ix_reg_its_marol", "its_no", "marol_file_no"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)

    marol_file_no: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    its_no: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    sector: Mapped[str | None] = mapped_column(String(100), nullable=True)
    subsector: Mapped[str | None] = mapped_column(String(100), nullable=True)
    flat_floor_wing: Mapped[str] = mapped_column(String(150), nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(20), nullable=False)
    whatsapp_number: Mapped[str] = mapped_column(String(20), nullable=False)
    email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    applicant_name: Mapped[str | None] = mapped_column(String(200), nullable=True)

    consent_accepted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    consent_statement: Mapped[str] = mapped_column(Text, nullable=False)
    consent_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    status: Mapped[ApplicationStatus] = mapped_column(
        SAEnum(ApplicationStatus, name="application_status_enum"),
        default=ApplicationStatus.PENDING_ADMIN_APPROVAL,
        nullable=False,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    admin_decision: Mapped["AdminDecision | None"] = relationship(
        back_populates="registration", uselist=False, cascade="all, delete-orphan"
    )
    receipts: Mapped[list["PaymentReceipt"]] = relationship(
        back_populates="registration", cascade="all, delete-orphan", order_by="PaymentReceipt.uploaded_at.desc()"
    )
    payment_verifications: Mapped[list["PaymentVerification"]] = relationship(
        back_populates="registration", cascade="all, delete-orphan", order_by="PaymentVerification.created_at.desc()"
    )
    audit_logs: Mapped[list["StatusAuditLog"]] = relationship(
        back_populates="registration", cascade="all, delete-orphan", order_by="StatusAuditLog.created_at.asc()"
    )


class AdminDecision(Base):
    __tablename__ = "admin_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    registration_id: Mapped[int] = mapped_column(
        ForeignKey("membership_registrations.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    decision: Mapped[str] = mapped_column(String(20), nullable=False)  # APPROVED | REJECTED
    admin_reference: Mapped[str] = mapped_column(String(128), nullable=False)
    decision_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    external_entry_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    external_event_id: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    raw_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    registration: Mapped["MembershipRegistration"] = relationship(back_populates="admin_decision")


class PaymentReceipt(Base):
    __tablename__ = "payment_receipts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    registration_id: Mapped[int] = mapped_column(
        ForeignKey("membership_registrations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    cloudinary_public_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    cloudinary_asset_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    cloudinary_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resource_type: Mapped[str] = mapped_column(String(32), nullable=False)
    file_format: Mapped[str] = mapped_column(String(16), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    is_authenticated_asset: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    registration: Mapped["MembershipRegistration"] = relationship(back_populates="receipts")


class PaymentVerification(Base):
    __tablename__ = "payment_verifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    registration_id: Mapped[int] = mapped_column(
        ForeignKey("membership_registrations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    receipt_id: Mapped[int | None] = mapped_column(
        ForeignKey("payment_receipts.id", ondelete="SET NULL"), nullable=True
    )
    verification_status: Mapped[str] = mapped_column(String(20), nullable=False)  # VERIFIED | REJECTED
    verification_reference: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    verifier_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    verification_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    external_event_id: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    raw_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    registration: Mapped["MembershipRegistration"] = relationship(back_populates="payment_verifications")


class StatusAuditLog(Base):
    __tablename__ = "status_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    registration_id: Mapped[int] = mapped_column(
        ForeignKey("membership_registrations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    to_status: Mapped[str] = mapped_column(String(40), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(40), nullable=False)
    actor_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    registration: Mapped["MembershipRegistration"] = relationship(back_populates="audit_logs")


class PortalSetting(Base):
    __tablename__ = "portal_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class WebhookEvent(Base):
    __tablename__ = "webhook_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)  # INBOUND | OUTBOUND
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(32), index=True, nullable=True)
    target_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)  # SUCCESS | FAILED | SKIPPED
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
