"""Deadline email reminder safety and timing tests."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.core.config import settings
from app.core.dependencies import get_current_active_user, require_cron_or_admin
from app.core.email_delivery import EmailNotConfiguredError, email_provider_configured
from app.main import app
from app.models.application import Application, ApplicationDeadline
from app.models.user import User
from app.services.application_workspace.reminder_offsets import (
    STANDARD_REMINDER_OFFSETS,
    merge_offset_sent,
    offsets_due_today,
)


class TestReminderOffsets:
    def test_standard_offsets(self):
        assert STANDARD_REMINDER_OFFSETS == (14, 7, 1)

    def test_fires_on_exact_offset_days(self):
        due = date(2026, 6, 15)
        assert offsets_due_today(due_date=due, offsets_sent=[], today=date(2026, 6, 1), is_completed=False) == [14]
        assert offsets_due_today(due_date=due, offsets_sent=[], today=date(2026, 6, 8), is_completed=False) == [7]
        assert offsets_due_today(due_date=due, offsets_sent=[], today=date(2026, 6, 14), is_completed=False) == [1]

    def test_skips_past_deadlines(self):
        due = date(2026, 1, 1)
        assert offsets_due_today(due_date=due, offsets_sent=[], today=date(2026, 1, 2), is_completed=False) == []

    def test_duplicate_suppression(self):
        due = date(2026, 6, 15)
        sent = merge_offset_sent([], 14)
        assert offsets_due_today(due_date=due, offsets_sent=sent, today=date(2026, 6, 1), is_completed=False) == []
        assert offsets_due_today(due_date=due, offsets_sent=sent, today=date(2026, 6, 8), is_completed=False) == [7]


class TestEmailProvider:
    def test_not_configured_by_default(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(settings, "email_provider", "none")
        monkeypatch.setattr(settings, "resend_api_key", None)
        monkeypatch.setattr(settings, "email_from_address", None)
        assert email_provider_configured() is False

    def test_resend_requires_key_and_from(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(settings, "email_provider", "resend")
        monkeypatch.setattr(settings, "resend_api_key", "key")
        monkeypatch.setattr(settings, "email_from_address", "GradPilot <reminders@example.com>")
        assert email_provider_configured() is True


class TestEmailPreferences:
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("sender", "limited"), [("onboarding@resend.dev", True), ("reminders@example.com", False)]
    )
    async def test_preferences_report_test_sender(self, client, monkeypatch: pytest.MonkeyPatch, sender, limited):
        monkeypatch.setattr(settings, "email_provider", "resend")
        monkeypatch.setattr(settings, "resend_api_key", "key")
        monkeypatch.setattr(settings, "email_from_address", sender)
        user = User(id=uuid4(), email="a@example.com", hashed_password="x", full_name="A")
        user.deadline_email_reminders_enabled = True
        app.dependency_overrides[get_current_active_user] = lambda: user
        try:
            response = await client.get("/api/v1/notifications/deadline-email-preferences")
        finally:
            app.dependency_overrides.clear()
        assert response.json() == {"deadline_email_reminders_enabled": True, "email_delivery_limited": limited}


class TestCronGate:
    @pytest.mark.asyncio
    async def test_reminders_process_requires_cron_or_admin(self, client, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(settings, "email_provider", "none")
        async def _deny():
            raise HTTPException(status_code=403, detail="Admin privileges or valid cron secret required")

        app.dependency_overrides[require_cron_or_admin] = _deny
        try:
            response = await client.post("/api/v1/applications/reminders/process")
            assert response.status_code == 403
        finally:
            app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_reminders_process_fails_clearly_without_provider(self, client, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(settings, "cron_secret", "cron-test")
        monkeypatch.setattr(settings, "email_provider", "none")
        monkeypatch.setattr(settings, "resend_api_key", None)

        response = await client.post(
            "/api/v1/applications/reminders/process",
            headers={"X-Cron-Secret": "cron-test"},
        )
        assert response.status_code == 503
        assert "not configured" in response.json()["detail"].lower()


class TestCrossUserIsolation:
    @pytest.mark.asyncio
    async def test_preview_scoped_to_authenticated_user(self):
        from app.services.application_workspace.deadline_reminder_service import DeadlineReminderService

        user_a = User(
            id=uuid4(),
            email="a@example.com",
            hashed_password="x",
            full_name="A",
            deadline_email_reminders_enabled=True,
        )
        user_b_id = uuid4()

        db = MagicMock()
        service = DeadlineReminderService(db)
        service.deadline_repo.list_for_user_applications = AsyncMock(return_value=[])
        service.saved_repo.list_for_user = AsyncMock(return_value=[])

        await service.preview_for_user(user_a)
        service.deadline_repo.list_for_user_applications.assert_awaited_once()
        assert service.deadline_repo.list_for_user_applications.await_args.args[0] == user_a.id
        assert service.deadline_repo.list_for_user_applications.await_args.args[0] != user_b_id

    @pytest.mark.asyncio
    async def test_process_send_marks_offset_without_affecting_other_users(self):
        from app.services.application_workspace.deadline_reminder_service import DeadlineReminderService

        user = User(
            id=uuid4(),
            email="student@example.com",
            hashed_password="x",
            full_name="Student",
            deadline_email_reminders_enabled=True,
            email_unsubscribe_token="tok",
        )
        application = Application(id=uuid4(), user_id=user.id, status="planning")
        application.user = user
        deadline = ApplicationDeadline(
            id=uuid4(),
            application_id=application.id,
            deadline_type="application",
            title="Apply",
            due_date=date(2026, 8, 15),
            reminder_offsets_sent=[],
            is_completed=False,
        )
        deadline.application = application

        db = MagicMock()
        service = DeadlineReminderService(db)
        service.deadline_repo.list_email_candidates = AsyncMock(return_value=[deadline])
        service.saved_repo.list_candidates_for_email = AsyncMock(return_value=[])
        service.deadline_repo.update = AsyncMock(side_effect=lambda d: d)
        service.ensure_unsubscribe_token = AsyncMock(return_value="tok")

        with patch("app.services.application_workspace.deadline_reminder_service.require_email_provider"):
            with patch(
                "app.services.application_workspace.deadline_reminder_service.send_deadline_reminder_email",
                new_callable=AsyncMock,
            ) as send_mock:
                with patch(
                    "app.services.application_workspace.deadline_reminder_service.datetime"
                ) as dt_mock:
                    dt_mock.now.return_value = MagicMock(date=lambda: date(2026, 8, 1))
                    sent = await service.process_all()

        assert len(sent) == 1
        assert deadline.reminder_offsets_sent == [14]
        send_mock.assert_awaited_once()
        assert send_mock.await_args.args[0].to_email == user.email

        with patch("app.services.application_workspace.deadline_reminder_service.require_email_provider"):
            with patch(
                "app.services.application_workspace.deadline_reminder_service.send_deadline_reminder_email",
                new_callable=AsyncMock,
            ) as send_mock2:
                with patch(
                    "app.services.application_workspace.deadline_reminder_service.datetime"
                ) as dt_mock:
                    dt_mock.now.return_value = MagicMock(date=lambda: date(2026, 8, 1))
                    sent_again = await service.process_all()

        assert sent_again == []
        send_mock2.assert_not_awaited()