"""Upload validation for document intelligence."""

from __future__ import annotations

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

ALLOWED_UPLOAD_MIME_TYPES = frozenset({
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/jpg",
})

_EXTENSION_MIME = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


def _infer_mime(file_name: str | None, declared: str | None) -> str | None:
    if declared and declared != "application/octet-stream":
        return declared.lower().split(";")[0].strip()
    if not file_name:
        return None
    lower = file_name.lower()
    for ext, mime in _EXTENSION_MIME.items():
        if lower.endswith(ext):
            return mime
    return None


async def read_and_validate_upload(file: UploadFile) -> tuple[bytes, str]:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file")

    if len(content) > settings.document_max_upload_bytes:
        max_mb = settings.document_max_upload_bytes // (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum upload size of {max_mb} MB",
        )

    mime = _infer_mime(file.filename, file.content_type)
    if mime not in ALLOWED_UPLOAD_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Allowed: PDF, PNG, JPEG",
        )
    return content, mime