"""Admin console API: auth gates and core operator flows."""

from __future__ import annotations

from datetime import UTC, date, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.core.dependencies import get_current_admin_user, get_current_user
from app.db.session import get_db
from app.main import app
from app.models.scholarship import Scholarship
from app.models.user import User
from app.schemas.admin import AdminOverviewResponse, AdminScholarshipUpdate, AdminUserUpdate
from app.services.admin import AdminService, _validate_scholarship_patch


def _student() -> User:
    return User(
        id=uuid4(),
        email="student@example.com",
        hashed_password="x",
        full_name="Student User",
        role="student",
        is_active=True,
        is_verified=True,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


def _admin() -> User:
    user = _student()
    user.id = uuid4()
    user.email = "admin@example.com"
    user.full_name = "Admin User"
    user.role = "admin"
    return user


def _scholarship(**overrides) -> Scholarship:
    base = dict(
        id=uuid4(),
        title="Test Grant",
        provider="Gov",
        currency="USD",
        deadline=date(2026, 6, 1),
        deadline_status="open",
        last_checked_at=datetime.now(UTC),
        is_active=True,
        research_required=False,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    base.update(overrides)
    return Scholarship(**base)


class TestAdminRouteAuth:
    @pytest.mark.asyncio
    async def test_overview_requires_admin(self, client):
        async def _deny():
            raise HTTPException(status_code=403, detail="Admin privileges required")

        app.dependency_overrides[get_current_admin_user] = _deny
        try:
            response = await client.get("/api/v1/admin/overview")
            assert response.status_code == 403
        finally:
            app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_overview_ok_for_admin(self, client, monkeypatch: pytest.MonkeyPatch):
        payload = {
            "users_total": 2,
            "users_active": 2,
            "applications_total": 1,
            "scholarships_total": 5,
            "scholarships_open": 3,
        }

        async def _fake_overview(self):
            return AdminOverviewResponse(**payload)

        monkeypatch.setattr(AdminService, "overview", _fake_overview)
        app.dependency_overrides[get_current_user] = lambda: _admin()
        try:
            response = await client.get("/api/v1/admin/overview")
            assert response.status_code == 200
            assert response.json() == payload
        finally:
            app.dependency_overrides.clear()


class TestAdminUserSafeguards:
    @pytest.mark.asyncio
    async def test_admin_cannot_demote_self(self, client):
        admin = _admin()
        app.dependency_overrides[get_current_user] = lambda: admin
        app.dependency_overrides[get_db] = lambda: AsyncMock()
        try:
            response = await client.patch(
                f"/api/v1/admin/users/{admin.id}",
                json={"role": "student"},
            )
            assert response.status_code == 400
            assert "own role" in response.json()["detail"].lower()
        finally:
            app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_admin_cannot_deactivate_self(self, client):
        admin = _admin()
        app.dependency_overrides[get_current_user] = lambda: admin
        app.dependency_overrides[get_db] = lambda: AsyncMock()
        try:
            response = await client.patch(
                f"/api/v1/admin/users/{admin.id}",
                json={"is_active": False},
            )
            assert response.status_code == 400
        finally:
            app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_service_blocks_self_role_change(self):
        admin = _admin()
        service = AdminService(AsyncMock())
        with pytest.raises(HTTPException) as exc:
            await service.update_user(admin, admin.id, AdminUserUpdate(role="student"))
        assert exc.value.status_code == 400


class TestAdminScholarshipValidation:
    def test_rejects_opens_after_deadline(self):
        row = _scholarship()
        patch = AdminScholarshipUpdate(opens_on=date(2026, 7, 1))
        with pytest.raises(HTTPException) as exc:
            _validate_scholarship_patch(row, patch)
        assert exc.value.status_code == 422

    @pytest.mark.asyncio
    async def test_patch_endpoint_surfaces_validation(self, client, monkeypatch: pytest.MonkeyPatch):
        row = _scholarship()

        async def _fake_update(self, scholarship_id, data):
            _validate_scholarship_patch(row, data)
            return MagicMock()

        monkeypatch.setattr(AdminService, "update_scholarship", _fake_update)
        app.dependency_overrides[get_current_user] = lambda: _admin()
        app.dependency_overrides[get_db] = lambda: AsyncMock()
        try:
            response = await client.patch(
                f"/api/v1/admin/scholarships/{row.id}",
                json={"opens_on": "2026-07-01"},
            )
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()