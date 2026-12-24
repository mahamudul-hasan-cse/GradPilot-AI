"""Pluggable OCR providers."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod

from app.services.document_intelligence.types import OCRResult


class OCRUnreadableError(Exception):
    """Raised when no trustworthy text can be extracted from the file bytes."""


_MIN_EXTRACTED_TEXT_CHARS = 20
_PRINTABLE_RATIO_MIN = 0.85


def _clean_extracted_text(text: str) -> str:
    """Strip NUL and other control characters that break Postgres text fields."""

    without_nul = text.replace("\x00", "")
    return re.sub(r"[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", without_nul).strip()


def _text_from_utf8_bytes(content: bytes) -> str:
    decoded = content.decode("utf-8", errors="ignore")
    cleaned = _clean_extracted_text(decoded)
    if len(cleaned) < _MIN_EXTRACTED_TEXT_CHARS:
        return ""
    printable = sum(1 for ch in cleaned if ch.isprintable() or ch in "\n\t")
    if printable / max(len(cleaned), 1) < _PRINTABLE_RATIO_MIN:
        return ""
    return cleaned


class OCRProvider(ABC):
    provider_name: str

    @abstractmethod
    async def extract_text(self, *, content: bytes, file_name: str, mime_type: str | None) -> OCRResult:
        pass


class FallbackOCRProvider(OCRProvider):
    """Development OCR — reads embedded UTF-8 text only; never invents document fields."""

    provider_name = "fallback"

    async def extract_text(self, *, content: bytes, file_name: str, mime_type: str | None) -> OCRResult:
        text = _text_from_utf8_bytes(content)
        if not text:
            raise OCRUnreadableError(
                "Could not read text from this file. Upload a readable PDF export or a plain-text sample; "
                "scanned images require a configured OCR engine (DOCUMENT_OCR_PROVIDER=tesseract)."
            )
        return OCRResult(raw_text=text, provider=self.provider_name, confidence=0.55)


class TesseractOCRProvider(OCRProvider):
    """Tesseract integration when optional dependencies are installed."""

    provider_name = "tesseract"

    async def extract_text(self, *, content: bytes, file_name: str, mime_type: str | None) -> OCRResult:
        try:
            import io

            import pytesseract  # type: ignore[import-untyped]
            from PIL import Image

            image = Image.open(io.BytesIO(content))
            text = _clean_extracted_text(pytesseract.image_to_string(image))
            if len(text) >= _MIN_EXTRACTED_TEXT_CHARS:
                return OCRResult(raw_text=text, provider=self.provider_name, confidence=0.80)
        except Exception:
            pass
        raise OCRUnreadableError(
            "Tesseract could not extract text from this image. Check image quality or upload a text-based PDF."
        )


def get_ocr_provider(provider: str = "fallback") -> OCRProvider:
    if provider == "tesseract":
        return TesseractOCRProvider()
    return FallbackOCRProvider()