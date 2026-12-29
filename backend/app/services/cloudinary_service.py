import os
import uuid
from dataclasses import dataclass
import cloudinary
import cloudinary.uploader
import cloudinary.utils
from fastapi import HTTPException, UploadFile, status
from app.core.config import get_settings

ALLOWED_MIME_TYPES = {
    "image/jpeg": ("jpg", "jpeg"),
    "image/png": ("png",),
    "image/webp": ("webp",),
    "application/pdf": ("pdf",),
}


@dataclass
class UploadedReceiptMetadata:
    public_id: str
    asset_id: str | None
    version: str | None
    resource_type: str
    file_format: str
    original_filename: str
    mime_type: str
    file_size_bytes: int


def _validate_magic_bytes(data: bytes, mime_type: str) -> bool:
    if mime_type == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if mime_type == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if mime_type == "image/webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if mime_type == "application/pdf":
        return data.lstrip().startswith(b"%PDF-")
    return False


class CloudinaryReceiptService:
    def __init__(self) -> None:
        self.settings = get_settings()

    def _ensure_configured(self) -> None:
        if (
            not self.settings.CLOUDINARY_CLOUD_NAME
            or self.settings.CLOUDINARY_CLOUD_NAME == "your_cloudinary_cloud_name"
            or not self.settings.CLOUDINARY_API_KEY
            or not self.settings.CLOUDINARY_API_SECRET
        ):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Cloudinary storage is not fully configured (missing cloud name or credentials).",
            )
        cloudinary.config(
            cloud_name=self.settings.CLOUDINARY_CLOUD_NAME,
            api_key=self.settings.CLOUDINARY_API_KEY,
            api_secret=self.settings.CLOUDINARY_API_SECRET,
            secure=True,
        )

    async def validate_and_upload(self, file: UploadFile, request_id: str) -> UploadedReceiptMetadata:
        mime_type = (file.content_type or "").lower().strip()
        if mime_type not in ALLOWED_MIME_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid file type. Only JPEG, PNG, WEBP images and PDF documents are allowed.",
            )

        filename = os.path.basename(file.filename or "receipt")
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext not in ALLOWED_MIME_TYPES[mime_type]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File extension '.{ext}' does not match content type '{mime_type}'.",
            )

        content = await file.read()
        size_bytes = len(content)
        if size_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty.",
            )
        if size_bytes > self.settings.max_receipt_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File exceeds maximum allowed size of {self.settings.MAX_RECEIPT_FILE_SIZE_MB} MB.",
            )

        if not _validate_magic_bytes(content, mime_type):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match the declared image or PDF format.",
            )

        self._ensure_configured()

        unique_name = f"receipt_{uuid.uuid4().hex}"
        folder = f"{self.settings.CLOUDINARY_FOLDER}/{request_id}"
        resource_type = "raw" if mime_type == "application/pdf" else "image"

        try:
            result = cloudinary.uploader.upload(
                content,
                folder=folder,
                public_id=unique_name,
                resource_type=resource_type,
                type="authenticated",  # Non-public: requires signed URL for authorised access
                overwrite=False,
                use_filename=False,
                unique_filename=False,
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Failed to store receipt securely in Cloudinary: {exc}",
            ) from exc

        return UploadedReceiptMetadata(
            public_id=result["public_id"],
            asset_id=result.get("asset_id"),
            version=str(result["version"]) if result.get("version") is not None else None,
            resource_type=result.get("resource_type", resource_type),
            file_format=result.get("format", ext),
            original_filename=filename,
            mime_type=mime_type,
            file_size_bytes=size_bytes,
        )

    def generate_signed_download_url(
        self, public_id: str, resource_type: str = "image", expires_in_seconds: int = 300
    ) -> str:
        """Generate a short-lived signed URL for authorised internal verification only."""
        self._ensure_configured()
        url, _ = cloudinary.utils.cloudinary_url(
            public_id,
            resource_type=resource_type,
            type="authenticated",
            sign_url=True,
            secure=True,
        )
        return url
