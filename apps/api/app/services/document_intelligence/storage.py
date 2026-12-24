"""Private storage for uploaded document bytes.

Local disk (``UPLOAD_BACKEND=local``) is for development and tests. On Azure App Service
with ``WEBSITES_ENABLE_APP_SERVICE_STORAGE=false`` that disk is ephemeral; production
should use ``UPLOAD_BACKEND=blob`` (Azure Blob Storage).

``file_url`` values are opaque handles, not public URLs:
- Local (scoped): ``/uploads/{user_id}/{object_name}``
- Local (legacy, pre-migration): ``/uploads/{object_name}`` — bytes may be missing after redeploy
- Blob: ``blob:{user_id}/{object_name}``
"""

from __future__ import annotations

import logging
import re
from abc import ABC, abstractmethod
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, status

from app.core.config import present_secret, settings

logger = logging.getLogger(__name__)

LOCAL_URL_PREFIX = "/uploads/"
BLOB_URL_PREFIX = "blob:"
_USER_ID_IN_LOCAL_PATH = re.compile(
    r"^/uploads/([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})/(.+)$"
)


class StorageNotConfiguredError(RuntimeError):
    """Raised when production expects blob storage but it is not configured."""


class UploadStorage(ABC):
    @abstractmethod
    def save(self, user_id: UUID, object_name: str, content: bytes) -> str:
        """Persist bytes privately for ``user_id`` and return an opaque ``file_url``."""

    @abstractmethod
    def load(self, user_id: UUID, file_url: str | None) -> bytes | None:
        """Load bytes when ``file_url`` belongs to ``user_id``; otherwise return None."""

    @abstractmethod
    def delete(self, user_id: UUID, file_url: str | None) -> None:
        """Remove one object; no-op when ``file_url`` is missing or not owned by ``user_id``."""

    @abstractmethod
    def delete_all_for_user(self, user_id: UUID) -> None:
        """Remove every object stored for ``user_id``."""


def _parse_blob_url(file_url: str) -> tuple[UUID, str] | None:
    if not file_url.startswith(BLOB_URL_PREFIX):
        return None
    rest = file_url[len(BLOB_URL_PREFIX) :]
    if "/" not in rest:
        return None
    user_part, object_name = rest.split("/", 1)
    try:
        return UUID(user_part), object_name
    except ValueError:
        return None


def _parse_local_url(file_url: str) -> tuple[UUID | None, str]:
    if not file_url.startswith(LOCAL_URL_PREFIX):
        raise ValueError("not a local upload url")
    relative = file_url[len(LOCAL_URL_PREFIX) :]
    match = _USER_ID_IN_LOCAL_PATH.match(file_url)
    if match:
        return UUID(match.group(1)), match.group(2)
    return None, relative


class LocalUploadStorage(UploadStorage):
    def __init__(self, base_dir: str | Path):
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve(self, user_id: UUID | None, object_name: str) -> Path:
        if not object_name or object_name in {".", ".."}:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid file name")
        if user_id is not None:
            base = (self.base_dir / str(user_id)).resolve()
            base.mkdir(parents=True, exist_ok=True)
        else:
            base = self.base_dir
        path = (base / object_name).resolve()
        if path.parent != base:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid file name")
        return path

    def save(self, user_id: UUID, object_name: str, content: bytes) -> str:
        self._resolve(user_id, object_name).write_bytes(content)
        return f"{LOCAL_URL_PREFIX}{user_id}/{object_name}"

    def load(self, user_id: UUID, file_url: str | None) -> bytes | None:
        if not file_url:
            return None
        try:
            owner, name = _parse_local_url(file_url)
        except ValueError:
            return None
        if owner is not None and owner != user_id:
            logger.warning("Refusing cross-user local upload read for user %s", user_id)
            return None
        try:
            path = self._resolve(owner, name) if owner is not None else self._resolve(None, name)
        except HTTPException:
            return None
        return path.read_bytes() if path.exists() else None

    def delete(self, user_id: UUID, file_url: str | None) -> None:
        if not file_url:
            return
        try:
            owner, name = _parse_local_url(file_url)
        except ValueError:
            return
        if owner is not None and owner != user_id:
            return
        try:
            path = self._resolve(owner, name) if owner is not None else self._resolve(None, name)
        except HTTPException:
            return
        if path.exists():
            path.unlink()

    def delete_all_for_user(self, user_id: UUID) -> None:
        user_dir = (self.base_dir / str(user_id)).resolve()
        if not user_dir.exists() or user_dir.parent != self.base_dir:
            return
        for child in user_dir.iterdir():
            if child.is_file():
                child.unlink()
        try:
            user_dir.rmdir()
        except OSError:
            pass


class AzureBlobUploadStorage(UploadStorage):
    def __init__(self, *, connection_string: str, container: str):
        from azure.core.exceptions import ResourceNotFoundError
        from azure.storage.blob import BlobServiceClient

        self._container = container
        self._ResourceNotFoundError = ResourceNotFoundError
        client = BlobServiceClient.from_connection_string(connection_string)
        self._container_client = client.get_container_client(container)
        try:
            self._container_client.get_container_properties()
        except ResourceNotFoundError:
            self._container_client.create_container()

    def _blob_name(self, user_id: UUID, object_name: str) -> str:
        return f"{user_id}/{object_name}"

    def _file_url(self, user_id: UUID, object_name: str) -> str:
        return f"{BLOB_URL_PREFIX}{user_id}/{object_name}"

    def save(self, user_id: UUID, object_name: str, content: bytes) -> str:
        self._container_client.upload_blob(
            name=self._blob_name(user_id, object_name),
            data=content,
            overwrite=True,
        )
        return self._file_url(user_id, object_name)

    def load(self, user_id: UUID, file_url: str | None) -> bytes | None:
        parsed = _parse_blob_url(file_url or "")
        if parsed is None:
            return None
        owner, object_name = parsed
        if owner != user_id:
            logger.warning("Refusing cross-user blob read for user %s", user_id)
            return None
        try:
            downloader = self._container_client.download_blob(self._blob_name(user_id, object_name))
            return downloader.readall()
        except self._ResourceNotFoundError:
            return None

    def delete(self, user_id: UUID, file_url: str | None) -> None:
        parsed = _parse_blob_url(file_url or "")
        if parsed is None:
            return
        owner, object_name = parsed
        if owner != user_id:
            return
        try:
            self._container_client.delete_blob(self._blob_name(user_id, object_name), delete_snapshots="include")
        except self._ResourceNotFoundError:
            pass

    def delete_all_for_user(self, user_id: UUID) -> None:
        prefix = f"{user_id}/"
        for blob in self._container_client.list_blobs(name_starts_with=prefix):
            try:
                self._container_client.delete_blob(blob.name, delete_snapshots="include")
            except self._ResourceNotFoundError:
                pass


_storage_singleton: UploadStorage | None = None


def get_upload_storage() -> UploadStorage:
    global _storage_singleton
    if _storage_singleton is not None:
        return _storage_singleton

    if settings.upload_backend == "blob":
        connection_string = present_secret(settings.azure_storage_connection_string)
        if not connection_string:
            if settings.is_production:
                raise StorageNotConfiguredError(
                    "UPLOAD_BACKEND=blob requires AZURE_STORAGE_CONNECTION_STRING in production"
                )
            logger.warning("UPLOAD_BACKEND=blob without AZURE_STORAGE_CONNECTION_STRING; using local disk")
            _storage_singleton = LocalUploadStorage(settings.document_upload_dir)
            return _storage_singleton
        _storage_singleton = AzureBlobUploadStorage(
            connection_string=connection_string,
            container=settings.azure_storage_upload_container,
        )
        return _storage_singleton

    _storage_singleton = LocalUploadStorage(settings.document_upload_dir)
    return _storage_singleton


def reset_upload_storage_for_tests() -> None:
    """Clear the cached backend (tests only)."""

    global _storage_singleton
    _storage_singleton = None