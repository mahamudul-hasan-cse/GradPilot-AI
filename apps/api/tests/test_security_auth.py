"""Security and auth hardening regression tests."""

from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.core.ai_quota import require_advisor_ai_quota, require_sop_ai_quota
from app.core.config import settings
from app.core.dependencies import get_current_admin_user, require_cron_or_admin
from app.core.email import normalize_email
from app.main import app
from app.models.user import User


def _student() -> User:
    return User(
        id=uuid4(),
        email="student@example.com",
        hashed_password="x",
        full_name="Student",
        role="student",
    )


def _admin() -> User:
    user = _student()
    user.role = "admin"
    user.email = "admin@example.com"
    return user


class TestEmailNormalization:
    def test_casefold_and_strip(self):
        assert normalize_email("  Student@Example.COM ") == "student@example.com"


class TestCronOrAdmin:
    async def test_student_without_secret_denied(self):
        with pytest.raises(HTTPException) as exc:
            await require_cron_or_admin(x_cron_secret=None, current_user=_student())
        assert exc.value.status_code == 403

    async def test_admin_allowed_without_secret(self):
        user = await require_cron_or_admin(x_cron_secret=None, current_user=_admin())
        assert user is not None
        assert user.role == "admin"

    async def test_cron_secret_allowed_without_user(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(settings, "cron_secret", "test-cron-secret")
        result = await require_cron_or_admin(
            x_cron_secret="test-cron-secret",
            current_user=None,
        )
        assert result is None

    async def test_wrong_cron_secret_denied(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(settings, "cron_secret", "expected")
        with pytest.raises(HTTPException) as exc:
            await require_cron_or_admin(x_cron_secret="wrong", current_user=_student())
        assert exc.value.status_code == 403


class TestCrossUserAdminEndpoints:
    @pytest.mark.asyncio
    async def test_application_analytics_denied_for_non_admin(self, client):
        async def _deny_admin():
            raise HTTPException(status_code=403, detail="Admin privileges required")

        app.dependency_overrides[get_current_admin_user] = _deny_admin
        try:
            response = await client.get("/api/v1/applications/analytics")
            assert response.status_code == 403
        finally:
            app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_planner_analytics_denied_for_non_admin(self, client):
        from app.core.dependencies import get_current_admin_user as planner_admin

        async def _deny_admin():
            raise HTTPException(status_code=403, detail="Admin privileges required")

        app.dependency_overrides[planner_admin] = _deny_admin
        try:
            response = await client.get("/api/v1/planner/analytics")
            assert response.status_code == 403
        finally:
            app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_reminders_process_denied_without_cron_or_admin(self, client):
        from app.core.dependencies import require_cron_or_admin as reminders_auth

        async def _deny():
            raise HTTPException(
                status_code=403,
                detail="Admin privileges or valid cron secret required",
            )

        app.dependency_overrides[reminders_auth] = _deny
        try:
            response = await client.post("/api/v1/applications/reminders/process")
            assert response.status_code == 403
        finally:
            app.dependency_overrides.clear()


class TestAIQuotas:
    async def test_advisor_quota_blocks_after_limit(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(settings, "ai_advisor_daily_limit", 2)
        monkeypatch.setattr(settings, "ai_rate_limit_window_seconds", 3600)
        monkeypatch.setattr(settings, "redis_enabled", False)

        user = _student()
        await require_advisor_ai_quota(current_user=user)
        await require_advisor_ai_quota(current_user=user)
        with pytest.raises(HTTPException) as exc:
            await require_advisor_ai_quota(current_user=user)
        assert exc.value.status_code == 429
        detail = exc.value.detail
        assert isinstance(detail, dict)
        assert detail.get("code") == "ai_quota_exceeded"
        assert "2" in detail.get("message", "")

    async def test_admin_bypasses_sop_quota(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(settings, "ai_sop_daily_limit", 1)
        monkeypatch.setattr(settings, "redis_enabled", False)

        admin = _admin()
        for _ in range(5):
            result = await require_sop_ai_quota(current_user=admin)
        assert result.role == "admin"