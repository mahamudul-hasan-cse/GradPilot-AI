"""Self-service account deletion.

The database tests run the real migrations on a throwaway Postgres database. Set TEST_DATABASE_URL to a
local server where the user may create databases, for example
``postgresql://gradpilot:password@localhost:5432/postgres``. CI always sets it.
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa
from azure.core.exceptions import ResourceNotFoundError, ServiceRequestError
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core import rate_limit
from app.core.config import settings
from app.core.password_reset_tokens import hash_reset_token
from app.core.security import create_access_token, create_refresh_token, get_password_hash
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services import account_deletion
from app.services.account_deletion import (
    ACCOUNT_BUSY_MESSAGE,
    FILES_NOT_REMOVED_MESSAGE,
    WRONG_PASSWORD_MESSAGE,
    account_delete_statements,
)
from app.services.document_intelligence import storage as storage_module
from app.services.document_intelligence.service import DocumentIntelligenceService, purge_user_files
from app.services.document_intelligence.storage import (
    AzureBlobUploadStorage,
    LocalUploadStorage,
    StorageNotConfiguredError,
)

DELETE_URL = "/api/v1/auth/account/delete"
PASSWORD = "Correct-horse-1"
API_DIR = Path(__file__).resolve().parents[1]


def _tables_linked_to_users(metadata: sa.MetaData) -> set[str]:
    """Tables that reference users directly or through another linked table."""

    linked = {"users"}
    while True:
        found = {
            table.name
            for table in metadata.tables.values()
            if any(fk.column.table.name in linked for fk in table.foreign_keys)
        }
        if found <= linked:
            return linked
        linked |= found


def test_every_table_linked_to_users_is_deleted_explicitly():
    covered = {statement.table.name for statement in account_delete_statements(uuid4(), "a@example.com")}
    assert covered == _tables_linked_to_users(Base.metadata) | {"waitlist_entries"}


# ── Storage ──────────────────────────────────────────────────────────────────


class FakeContainerClient:
    def __init__(self, names: list[str]):
        self.names = set(names)
        self.failing: set[str] = set()

    def list_blobs(self, name_starts_with: str):
        return [SimpleNamespace(name=n) for n in sorted(self.names) if n.startswith(name_starts_with)]

    def delete_blob(self, name: str, **_: object) -> None:
        if name in self.failing:
            raise ServiceRequestError("storage is down")
        if name not in self.names:
            raise ResourceNotFoundError("missing")
        self.names.remove(name)


def _blob_storage(names: list[str]) -> tuple[AzureBlobUploadStorage, FakeContainerClient]:
    storage = AzureBlobUploadStorage.__new__(AzureBlobUploadStorage)
    client = FakeContainerClient(names)
    storage._container_client = client
    storage._ResourceNotFoundError = ResourceNotFoundError
    return storage, client


@pytest.fixture
def upload_dir(tmp_path, monkeypatch) -> Path:
    directory = tmp_path / "uploads"
    monkeypatch.setattr(settings, "document_upload_dir", str(directory))
    return directory


@pytest.fixture
def local_storage(upload_dir, monkeypatch) -> LocalUploadStorage:
    storage = LocalUploadStorage(upload_dir)
    monkeypatch.setattr(storage_module, "_storage_singleton", storage)
    return storage


class TestPurgeUserFiles:
    def test_local_removes_only_this_users_files(self, local_storage: LocalUploadStorage):
        user_id, other_id = uuid4(), uuid4()
        mine = local_storage.save(user_id, "mine.pdf", b"mine")
        local_storage.save(user_id, "untracked.pdf", b"no upload record")
        other = local_storage.save(other_id, "other.pdf", b"other")
        (local_storage.base_dir / "legacy.pdf").write_bytes(b"legacy")

        purge_user_files(user_id, [mine, "/uploads/legacy.pdf", f"/uploads/{user_id}/gone.pdf", "/uploads/gone.pdf"])

        assert not (local_storage.base_dir / str(user_id)).exists()
        assert not (local_storage.base_dir / "legacy.pdf").exists()
        assert local_storage.load(other_id, other) == b"other"

    def test_blob_removes_only_this_users_files(self, upload_dir, monkeypatch):
        user_id, other_id = uuid4(), uuid4()
        storage, client = _blob_storage([f"{user_id}/a.pdf", f"{user_id}/untracked.pdf", f"{other_id}/b.pdf"])
        monkeypatch.setattr(storage_module, "_storage_singleton", storage)

        purge_user_files(user_id, [f"blob:{user_id}/a.pdf", f"blob:{user_id}/gone.pdf", "/uploads/gone.pdf"])

        assert client.names == {f"{other_id}/b.pdf"}
        assert not upload_dir.exists()

    def test_blob_backend_also_clears_files_left_on_local_disk(self, upload_dir, monkeypatch):
        user_id = uuid4()
        old_url = LocalUploadStorage(upload_dir).save(user_id, "old.pdf", b"before blob storage")
        storage, _ = _blob_storage([])
        monkeypatch.setattr(storage_module, "_storage_singleton", storage)

        purge_user_files(user_id, [old_url])

        assert LocalUploadStorage(upload_dir).load(user_id, old_url) is None

    def test_blob_outage_is_raised(self, upload_dir, monkeypatch):
        user_id = uuid4()
        storage, client = _blob_storage([f"{user_id}/a.pdf"])
        client.failing = {f"{user_id}/a.pdf"}
        monkeypatch.setattr(storage_module, "_storage_singleton", storage)
        with pytest.raises(ServiceRequestError):
            purge_user_files(user_id, [])

    def test_blob_records_are_not_ignored_when_api_uses_local_storage(self, local_storage):
        user_id = uuid4()
        with pytest.raises(StorageNotConfiguredError):
            purge_user_files(user_id, [f"blob:{user_id}/a.pdf"])


@pytest.mark.asyncio
async def test_upload_that_loses_the_race_with_deletion_leaves_no_file(local_storage, monkeypatch):
    user_id = uuid4()
    monkeypatch.setattr(
        "app.services.document_intelligence.service.read_and_validate_upload",
        AsyncMock(return_value=(b"%PDF-1.4", "application/pdf")),
    )
    service = DocumentIntelligenceService(MagicMock())
    service.doc_repo = AsyncMock()
    service.doc_repo.create.side_effect = RuntimeError("foreign key violation")

    with pytest.raises(RuntimeError):
        await service.upload(SimpleNamespace(id=user_id), SimpleNamespace(filename="cv.pdf"))

    assert list((local_storage.base_dir / str(user_id)).iterdir()) == []


@pytest.mark.asyncio
async def test_cached_data_is_cleared(monkeypatch):
    user_id, session_id = uuid4(), uuid4()
    mine, other = f'{{"user_id": "{user_id}"}}', f'{{"user_id": "{uuid4()}"}}'
    client = AsyncMock()
    client.lrange.return_value = [mine, other]
    monkeypatch.setattr(settings, "redis_enabled", True)
    monkeypatch.setattr(account_deletion.redis, "from_url", lambda *_, **__: client)

    await account_deletion._clear_cached_data(user_id, [session_id])

    deleted = client.delete.await_args.args
    assert f"twin:events:{user_id}" in deleted
    assert f"knowledge:memory:{session_id}" in deleted
    assert sum(key.startswith("planner:plans:") for key in deleted) == 84
    client.lrem.assert_awaited_once_with("docintel:queue", 0, mine)


# ── Endpoint against real Postgres ───────────────────────────────────────────


@pytest.fixture(scope="module")
def database_url():
    server = os.environ.get("TEST_DATABASE_URL")
    if not server:
        pytest.skip("TEST_DATABASE_URL is not set")
    admin_url = make_url(server).set(drivername="postgresql+psycopg2")
    name = f"gradpilot_test_{uuid4().hex}"
    admin = sa.create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(sa.text(f'CREATE DATABASE "{name}"'))
    url = admin_url.set(database=name)
    try:
        subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=API_DIR,
            env={
                **os.environ,
                "DATABASE_URL": url.set(drivername="postgresql").render_as_string(hide_password=False),
                "DATABASE_URL_SYNC": url.render_as_string(hide_password=False),
            },
            check=True,
            capture_output=True,
        )
        yield url
    finally:
        with admin.connect() as connection:
            connection.execute(sa.text(f'DROP DATABASE "{name}" WITH (FORCE)'))
        admin.dispose()


@pytest.fixture(scope="module")
def sync_engine(database_url):
    engine = sa.create_engine(database_url, poolclass=NullPool)
    yield engine
    engine.dispose()


@pytest.fixture(scope="module")
def schema(sync_engine) -> sa.MetaData:
    """The migrated schema, so a table is covered even when it has no model."""

    metadata = sa.MetaData()
    metadata.reflect(sync_engine)
    return metadata


@pytest.fixture
def use_database(database_url, monkeypatch):
    engine = create_async_engine(database_url.set(drivername="postgresql+asyncpg"), poolclass=NullPool)
    sessions = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)

    async def override_get_db():
        async with sessions() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    monkeypatch.setattr(settings, "redis_enabled", False)
    monkeypatch.setattr(rate_limit, "_limiter_singleton", rate_limit.RateLimiter())
    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)


def _value_for(column: sa.Column):
    kind = column.type
    if isinstance(kind, sa.Uuid):
        return uuid4()
    if isinstance(kind, sa.Boolean):
        return True
    if isinstance(kind, sa.Integer):
        return 1
    if isinstance(kind, sa.Numeric):
        return Decimal("1")
    if isinstance(kind, sa.DateTime):
        return datetime(2030, 1, 1, tzinfo=UTC)
    if isinstance(kind, sa.Date):
        return date(2030, 1, 1)
    if isinstance(kind, sa.JSON):
        return {"private": "data"}
    if isinstance(kind, sa.ARRAY):
        return ["private"]
    return uuid4().hex[: getattr(kind, "length", None) or 32]


class Student:
    """One row in every table linked to users, plus a waitlist entry and a stored file."""

    def __init__(self, engine: sa.Engine, schema: sa.MetaData, storage: LocalUploadStorage):
        self.email = f"{uuid4().hex}@example.com"
        self.row_ids: dict[str, UUID] = {}
        linked = _tables_linked_to_users(schema) | {"waitlist_entries"}
        with engine.begin() as connection:
            for table in schema.sorted_tables:
                if table.name in linked:
                    row = self._row(table, storage)
                    for column in table.columns:
                        if row[column.name] is None and not column.nullable:
                            row[column.name] = self._insert_catalog_row(connection, column)
                    connection.execute(table.insert().values(row))
        self.id = self.row_ids["users"]
        self.headers = {"Authorization": f"Bearer {create_access_token(self.id)}"}

    @staticmethod
    def _insert_catalog_row(connection: sa.Connection, column: sa.Column) -> UUID:
        (key,) = column.foreign_keys
        parent = key.column.table
        row = {c.name: None if c.foreign_keys else _value_for(c) for c in parent.columns}
        connection.execute(parent.insert().values(row))
        return row["id"]

    def _row(self, table: sa.Table, storage: LocalUploadStorage) -> dict:
        row = {}
        for column in table.columns:
            targets = [fk.column.table.name for fk in column.foreign_keys]
            if targets:
                # Self references and optional catalog references stay empty.
                row[column.name] = self.row_ids.get(targets[0])
            else:
                row[column.name] = _value_for(column)
        self.row_ids[table.name] = row["id"]
        if table.name == "users":
            row |= {"email": self.email, "hashed_password": get_password_hash(PASSWORD)}
        elif table.name == "waitlist_entries":
            row["email"] = self.email
        elif table.name == "document_uploads":
            self.file_url = storage.save(row["user_id"], "transcript.pdf", b"private")
            row["file_url"] = self.file_url
        elif table.name == "password_reset_tokens":
            self.reset_token = uuid4().hex
            row |= {"token_hash": hash_reset_token(self.reset_token), "used_at": None}
        return row

    def rows(self, engine: sa.Engine, schema: sa.MetaData) -> dict[str, tuple]:
        everything = _all_rows(engine, schema)
        return {
            name: everything[name][row_id] for name, row_id in self.row_ids.items() if row_id in everything[name]
        }


def _all_rows(engine: sa.Engine, schema: sa.MetaData) -> dict[str, dict[UUID, tuple]]:
    with engine.connect() as connection:
        return {
            name: {row.id: tuple(row) for row in connection.execute(table.select())}
            for name, table in schema.tables.items()
            if "id" in table.columns
        }


@pytest.fixture
def students(use_database, sync_engine, schema, local_storage):
    return Student(sync_engine, schema, local_storage), Student(sync_engine, schema, local_storage)


def _payload(password: str = PASSWORD, confirmation: str = "DELETE") -> dict:
    return {"current_password": password, "confirmation": confirmation}


@pytest.mark.asyncio
class TestDeleteAccountEndpoint:
    async def test_removes_everything_and_leaves_other_user_untouched(
        self, client, students, sync_engine, schema, local_storage
    ):
        student, other = students
        assert len(student.rows(sync_engine, schema)) == len(student.row_ids) > 30
        before = _all_rows(sync_engine, schema)

        response = await client.post(DELETE_URL, json=_payload(), headers=student.headers)

        assert response.status_code == 200, response.text
        expected = {
            name: {row_id: row for row_id, row in rows.items() if row_id != student.row_ids.get(name)}
            for name, rows in before.items()
        }
        assert _all_rows(sync_engine, schema) == expected
        assert len(other.rows(sync_engine, schema)) == len(other.row_ids)
        assert local_storage.load(student.id, student.file_url) is None
        assert local_storage.load(other.id, other.file_url) == b"private"

    async def test_sessions_and_reset_links_stop_and_email_can_register_again(self, client, students):
        student, _ = students
        refresh = {"refresh_token": create_refresh_token(student.id)}
        login = {"email": student.email, "password": PASSWORD}
        assert (await client.get("/api/v1/auth/me", headers=student.headers)).status_code == 200

        assert (await client.post(DELETE_URL, json=_payload(), headers=student.headers)).status_code == 200

        me = await client.get("/api/v1/auth/me", headers=student.headers)
        assert me.status_code == 401
        # The web app looks for this text to clear a deleted user's session.
        assert me.json()["detail"] == "User not found"
        assert (await client.post("/api/v1/auth/refresh", json=refresh)).status_code == 401
        assert (await client.post("/api/v1/auth/login", json=login)).status_code == 401
        reset = {"token": student.reset_token, "password": "Another-pass-1"}
        assert (await client.post("/api/v1/auth/password-reset/complete", json=reset)).status_code == 400

        again = await client.post("/api/v1/auth/register", json={**login, "full_name": "New Start"})
        assert again.status_code == 201
        assert again.json()["id"] != str(student.id)
        assert (await client.get("/api/v1/auth/me", headers=student.headers)).status_code == 401

    async def test_wrong_password_or_missing_confirmation_deletes_nothing(
        self, client, students, sync_engine, schema, local_storage
    ):
        student, _ = students
        before = student.rows(sync_engine, schema)

        wrong = await client.post(DELETE_URL, json=_payload("not-my-password"), headers=student.headers)
        assert (wrong.status_code, wrong.json()["detail"]) == (403, WRONG_PASSWORD_MESSAGE)
        for body in (_payload(confirmation="yes"), {"current_password": PASSWORD}, {"confirmation": "DELETE"}):
            assert (await client.post(DELETE_URL, json=body, headers=student.headers)).status_code == 422
        assert (await client.post(DELETE_URL, json=_payload())).status_code == 401
        assert (await client.delete("/api/v1/auth/account", headers=student.headers)).status_code == 404

        assert student.rows(sync_engine, schema) == before
        assert local_storage.load(student.id, student.file_url) == b"private"

    async def test_attempts_are_limited_per_account(self, client, students, sync_engine, schema, monkeypatch):
        student, other = students
        monkeypatch.setattr(settings, "auth_account_delete_max_attempts", 2)
        for _ in range(2):
            guess = await client.post(DELETE_URL, json=_payload("guess"), headers=student.headers)
            assert guess.status_code == 403

        blocked = await client.post(DELETE_URL, json=_payload(), headers=student.headers)

        assert blocked.status_code == 429
        assert "users" in student.rows(sync_engine, schema)
        assert (await client.post(DELETE_URL, json=_payload(), headers=other.headers)).status_code == 200

    async def test_storage_failure_keeps_the_account_and_retry_works(
        self, client, students, sync_engine, schema, local_storage, monkeypatch
    ):
        student, _ = students
        before = student.rows(sync_engine, schema)

        with monkeypatch.context() as outage:
            outage.setattr(local_storage, "delete_all_for_user", MagicMock(side_effect=OSError("disk error")))
            failed = await client.post(DELETE_URL, json=_payload(), headers=student.headers)
        assert (failed.status_code, failed.json()["detail"]) == (503, FILES_NOT_REMOVED_MESSAGE)
        assert student.rows(sync_engine, schema) == before

        # The upload record now points to a file that the failed attempt already removed.
        retry = await client.post(DELETE_URL, json=_payload(), headers=student.headers)
        assert retry.status_code == 200
        assert student.rows(sync_engine, schema) == {}

    async def test_row_locked_by_another_task_keeps_account_and_files(
        self, client, students, sync_engine, schema, local_storage, monkeypatch
    ):
        student, _ = students
        monkeypatch.setattr(account_deletion, "_LOCK_TIMEOUT", "100ms")
        uploads = schema.tables["document_uploads"]
        with sync_engine.begin() as worker:
            worker.execute(uploads.select().where(uploads.c.user_id == student.id).with_for_update())
            busy = await client.post(DELETE_URL, json=_payload(), headers=student.headers)

        assert (busy.status_code, busy.json()["detail"]) == (503, ACCOUNT_BUSY_MESSAGE)
        assert len(student.rows(sync_engine, schema)) == len(student.row_ids)
        assert local_storage.load(student.id, student.file_url) == b"private"
