"""OCR must not invent scores or leave NUL bytes for Postgres."""

import pytest

from app.services.document_intelligence.ocr.providers import FallbackOCRProvider, OCRUnreadableError, _clean_extracted_text


class TestOCRSafety:
    @pytest.mark.asyncio
    async def test_does_not_invent_ielts_from_filename(self):
        ocr = FallbackOCRProvider()
        with pytest.raises(OCRUnreadableError):
            await ocr.extract_text(content=b"short", file_name="ielts_trf.pdf", mime_type="application/pdf")

    def test_clean_extracted_text_strips_nul(self):
        assert "\x00" not in _clean_extracted_text("hello\x00world")