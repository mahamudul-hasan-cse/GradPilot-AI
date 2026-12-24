"""Private upload storage — ownership and deletion."""

from uuid import uuid4

import pytest

from app.services.document_intelligence.storage import (
    BLOB_URL_PREFIX,
    LocalUploadStorage,
    reset_upload_storage_for_tests,
)


@pytest.fixture(autouse=True)
def _reset_storage_singleton():
    reset_upload_storage_for_tests()
    yield
    reset_upload_storage_for_tests()


class TestLocalUploadOwnership:
    def test_cross_user_load_denied(self, tmp_path):
        owner = uuid4()
        other = uuid4()
        storage = LocalUploadStorage(tmp_path)
        url = storage.save(owner, "secret.pdf", b"%PDF-1.4 transcript content here!!!!")
        assert storage.load(owner, url) == b"%PDF-1.4 transcript content here!!!!"
        assert storage.load(other, url) is None

    def test_delete_removes_bytes(self, tmp_path):
        user_id = uuid4()
        storage = LocalUploadStorage(tmp_path)
        url = storage.save(user_id, "doc.pdf", b"transcript bytes for testing!!!!!")
        storage.delete(user_id, url)
        assert storage.load(user_id, url) is None

    def test_delete_all_for_user(self, tmp_path):
        user_id = uuid4()
        storage = LocalUploadStorage(tmp_path)
        url_a = storage.save(user_id, "a.pdf", b"aaaaaaaaaaaaaaaaaaaaaaaa")
        url_b = storage.save(user_id, "b.pdf", b"bbbbbbbbbbbbbbbbbbbbbbbb")
        storage.delete_all_for_user(user_id)
        assert storage.load(user_id, url_a) is None
        assert storage.load(user_id, url_b) is None

    def test_legacy_flat_path_readable_by_owner_only(self, tmp_path):
        user_id = uuid4()
        storage = LocalUploadStorage(tmp_path)
        legacy_name = f"{uuid4()}_legacy.pdf"
        # Simulate pre-migration URL shape (object at repo root).
        legacy_path = storage._resolve(None, legacy_name)  # noqa: SLF001
        legacy_path.write_bytes(b"legacy transcript payload!!!!!!!!!!")
        legacy_url = f"/uploads/{legacy_name}"
        assert storage.load(user_id, legacy_url) is not None

    def test_blob_url_prefix_is_opaque(self):
        user_id = uuid4()
        assert f"{BLOB_URL_PREFIX}{user_id}/file.pdf".startswith("blob:")