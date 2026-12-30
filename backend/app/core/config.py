from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Maktabat Hamidiyah - Marol Membership Portal"
    APP_ENV: str = "development"
    DEBUG: bool = False
    SECRET_KEY: str = "change-me-in-production"
    ALLOWED_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DATABASE_URL: str = "postgresql+psycopg2://maktabat_user:maktabat_pass@localhost:5432/maktabat_portal"

    CLOUDINARY_CLOUD_NAME: str = ""
    CLOUDINARY_API_KEY: str = ""
    CLOUDINARY_API_SECRET: str = ""
    CLOUDINARY_FOLDER: str = "maktabat_hamidiyah/receipts"
    MAX_RECEIPT_FILE_SIZE_MB: int = 5

    N8N_BASE_URL: str = "http://localhost:5678"
    N8N_WEBHOOK_REGISTRATION_SUBMITTED: str = "http://localhost:5678/webhook/mhm-registration-submitted"
    N8N_WEBHOOK_ADMIN_DECISION: str = "http://localhost:5678/webhook/mhm-admin-decision"
    N8N_WEBHOOK_RECEIPT_SUBMITTED: str = "http://localhost:5678/webhook/mhm-receipt-submitted"
    N8N_WEBHOOK_PAYMENT_VERIFICATION: str = "http://localhost:5678/webhook/mhm-payment-verification"
    N8N_OUTBOUND_AUTH_TOKEN: str = ""

    ADMIN_PORTAL_USERNAME: str = "admin"
    ADMIN_PORTAL_PASSWORD: str = "admin123"
    ADMIN_TOKEN_EXPIRE_MINUTES: int = 480

    PAYMENT_VERIFICATION_API_KEY: str = ""
    PAYMENT_VERIFICATION_HMAC_SECRET: str = ""
    RECEIPT_HANDOFF_WEBHOOK_URL: str = ""
    RECEIPT_HANDOFF_API_KEY: str = ""

    PORTAL_WHATSAPP_NUMBER: str = "910000000000"
    PORTAL_EFFECTIVE_DATE: str = "[TO_BE_CONFIGURED_EFFECTIVE_DATE]"
    PORTAL_MEMBERSHIP_FEES: str = "[TO_BE_CONFIGURED_FEE_STRUCTURE]"
    PORTAL_VENUE: str = "[TO_BE_CONFIGURED_LIBRARY_VENUE]"
    PORTAL_LIBRARY_TIMINGS: str = "[TO_BE_CONFIGURED_LIBRARY_TIMINGS]"
    PORTAL_CONTACT_EMAIL: str = "[TO_BE_CONFIGURED_CONTACT_EMAIL]"
    PORTAL_CONTACT_PHONE: str = "[TO_BE_CONFIGURED_CONTACT_PHONE]"
    PORTAL_IJAAMAT_URL: str = "[TO_BE_CONFIGURED_IJAAMAT_PORTAL_URL]"
    PORTAL_RECEIPT_UPLOAD_URL: str = "http://localhost:5173/receipt-upload"

    @property
    def cors_origins(self) -> List[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]

    @property
    def max_receipt_bytes(self) -> int:
        return self.MAX_RECEIPT_FILE_SIZE_MB * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
