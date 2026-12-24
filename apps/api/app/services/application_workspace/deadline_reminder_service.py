"""Process and preview deadline reminder emails."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.email_delivery import (
    DeadlineReminderEmail,
    EmailNotConfiguredError,
    require_email_provider,
    send_deadline_reminder_email,
)
from app.models.application import ApplicationDeadline
from app.models.saved_scholarship_deadline import SavedScholarshipDeadline
from app.models.user import User
from app.repositories.application_deadline import ApplicationDeadlineRepository
from app.repositories.saved_scholarship_deadline import SavedScholarshipDeadlineRepository
from app.repositories.user import UserRepository
from app.services.application_workspace.reminder_offsets import (
    merge_offset_sent,
    offsets_due_today,
)


class DeadlineReminderService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.deadline_repo = ApplicationDeadlineRepository(db)
        self.saved_repo = SavedScholarshipDeadlineRepository(db)
        self.user_repo = UserRepository(db)

    async def ensure_unsubscribe_token(self, user: User) -> str:
        if user.email_unsubscribe_token:
            return user.email_unsubscribe_token
        token = secrets.token_urlsafe(32)
        user.email_unsubscribe_token = token
        await self.user_repo.update(user)
        return token

    async def set_opt_in(self, user: User, *, enabled: bool) -> User:
        user.deadline_email_reminders_enabled = enabled
        if enabled:
            await self.ensure_unsubscribe_token(user)
        return await self.user_repo.update(user)

    async def unsubscribe_by_token(self, token: str) -> bool:
        user = await self.user_repo.get_by_unsubscribe_token(token)
        if user is None:
            return False
        user.deadline_email_reminders_enabled = False
        await self.user_repo.update(user)
        return True

    def _unsubscribe_url(self, token: str) -> str:
        web_base = (settings.web_app_url or "").rstrip("/")
        if web_base:
            return f"{web_base}/unsubscribe?token={token}"
        base = (settings.app_public_url or "").rstrip("/")
        prefix = settings.api_v1_prefix.rstrip("/")
        if base:
            return f"{base}{prefix}/notifications/unsubscribe?token={token}"
        return f"{prefix}/notifications/unsubscribe?token={token}"

    async def preview_for_user(self, user: User) -> list[dict]:
        today = datetime.now(UTC).date()
        items: list[dict] = []

        if not user.deadline_email_reminders_enabled:
            return items

        for deadline in await self.deadline_repo.list_for_user_applications(user.id, today=today):
            for offset in offsets_due_today(
                due_date=deadline.due_date,
                offsets_sent=deadline.reminder_offsets_sent,
                today=today,
                is_completed=deadline.is_completed,
            ):
                items.append(self._preview_item("application_deadline", deadline, offset))

        for saved in await self.saved_repo.list_for_user(user.id):
            for offset in offsets_due_today(
                due_date=saved.due_date,
                offsets_sent=saved.reminder_offsets_sent,
                today=today,
                is_completed=saved.is_completed,
            ):
                items.append(
                    {
                        "source": "saved_scholarship",
                        "id": str(saved.id),
                        "title": saved.title,
                        "due_date": saved.due_date.isoformat(),
                        "days_before": offset,
                    }
                )
        return items

    def _preview_item(self, source: str, deadline: ApplicationDeadline, offset: int) -> dict:
        return {
            "source": source,
            "id": str(deadline.id),
            "application_id": str(deadline.application_id),
            "title": deadline.title,
            "due_date": deadline.due_date.isoformat(),
            "days_before": offset,
        }

    async def process_all(self) -> list[dict]:
        require_email_provider()
        today = datetime.now(UTC).date()
        sent: list[dict] = []

        for deadline in await self.deadline_repo.list_email_candidates(today=today):
            user = deadline.application.user
            offsets = offsets_due_today(
                due_date=deadline.due_date,
                offsets_sent=deadline.reminder_offsets_sent,
                today=today,
                is_completed=deadline.is_completed,
            )
            for offset in offsets:
                detail = await self._send_application_deadline(user, deadline, offset)
                sent.append(detail)

        for saved in await self.saved_repo.list_candidates_for_email(today=today):
            user = saved.user
            offsets = offsets_due_today(
                due_date=saved.due_date,
                offsets_sent=saved.reminder_offsets_sent,
                today=today,
                is_completed=saved.is_completed,
            )
            for offset in offsets:
                detail = await self._send_saved_scholarship(user, saved, offset)
                sent.append(detail)

        return sent

    async def _send_application_deadline(
        self, user: User, deadline: ApplicationDeadline, offset: int
    ) -> dict:
        token = await self.ensure_unsubscribe_token(user)
        await send_deadline_reminder_email(
            DeadlineReminderEmail(
                to_email=user.email,
                student_name=user.full_name,
                deadline_title=deadline.title,
                due_date_iso=deadline.due_date.isoformat(),
                days_remaining=offset,
                unsubscribe_url=self._unsubscribe_url(token),
            )
        )
        deadline.reminder_offsets_sent = merge_offset_sent(deadline.reminder_offsets_sent, offset)
        deadline.reminder_sent_at = datetime.now(UTC)
        await self.deadline_repo.update(deadline)
        return {
            "user_id": str(user.id),
            "source": "application_deadline",
            "deadline_id": str(deadline.id),
            "days_before": offset,
            "title": deadline.title,
            "due_date": deadline.due_date.isoformat(),
        }

    async def _send_saved_scholarship(
        self, user: User, saved: SavedScholarshipDeadline, offset: int
    ) -> dict:
        token = await self.ensure_unsubscribe_token(user)
        await send_deadline_reminder_email(
            DeadlineReminderEmail(
                to_email=user.email,
                student_name=user.full_name,
                deadline_title=saved.title,
                due_date_iso=saved.due_date.isoformat(),
                days_remaining=offset,
                unsubscribe_url=self._unsubscribe_url(token),
            )
        )
        saved.reminder_offsets_sent = merge_offset_sent(saved.reminder_offsets_sent, offset)
        await self.saved_repo.update(saved)
        return {
            "user_id": str(user.id),
            "source": "saved_scholarship",
            "saved_deadline_id": str(saved.id),
            "days_before": offset,
            "title": saved.title,
            "due_date": saved.due_date.isoformat(),
        }


__all__ = ["DeadlineReminderService", "EmailNotConfiguredError"]