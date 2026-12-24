"""Upload storage is synchronous (Azure Blob), so it must not run on the event loop."""

from __future__ import annotations

import threading
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.models.document_intelligence import DocumentUpload
from app.models.user import User
from app.services.document_intelligence import pipeline as pipeline_module
from app.services.document_intelligence import service as service_module
from app.services.document_intelligence.pipeline import DocumentPipeline
from app.services.document_intelligence.service import DocumentIntelligenceService


@pytest.mark.asyncio
async def test_upload_saves_off_the_event_loop(monkeypatch: pytest.MonkeyPatch):
    threads: list[int] = []
    service = DocumentIntelligenceService(MagicMock())
    service.storage = MagicMock()
    service.storage.save = lambda *args: threads.append(threading.get_ident()) or "blob:x/y"
    service.doc_repo = AsyncMock()
    service.job_repo = AsyncMock()
    service.twin_sync = AsyncMock()
    service.queue = AsyncMock()
    service._to_response = MagicMock()
    monkeypatch.setattr(
        service_module, "read_and_validate_upload", AsyncMock(return_value=(b"%PDF-1.4", "application/pdf"))
    )

    user = User(id=uuid4(), email="a@example.com", hashed_password="x", full_name="A")
    await service.upload(user, MagicMock(filename="sop.pdf"), background_tasks=MagicMock())

    assert threads and threads[0] != threading.get_ident()


@pytest.mark.asyncio
async def test_pipeline_loads_off_the_event_loop(monkeypatch: pytest.MonkeyPatch):
    threads: list[int] = []
    storage = MagicMock()
    storage.load = lambda *args: threads.append(threading.get_ident()) or b"content"
    monkeypatch.setattr(pipeline_module, "get_upload_storage", lambda: storage)

    document = DocumentUpload(id=uuid4(), user_id=uuid4(), file_url="blob:x/y")
    assert await DocumentPipeline(MagicMock())._load_content(document) == b"content"

    assert threads and threads[0] != threading.get_ident()
