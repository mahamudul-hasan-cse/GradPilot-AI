from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.application import Application, ApplicationDeadline
from app.models.user import User
from app.repositories.base import BaseRepository


class ApplicationDeadlineRepository(BaseRepository[ApplicationDeadline]):
    def __init__(self, db: AsyncSession):
        super().__init__(db, ApplicationDeadline)

    async def get_by_application(self, application_id) -> list[ApplicationDeadline]:
        result = await self.db.execute(
            select(ApplicationDeadline)
            .where(ApplicationDeadline.application_id == application_id)
            .order_by(ApplicationDeadline.due_date)
        )
        return list(result.scalars().all())

    async def get_for_application(self, deadline_id, application_id) -> ApplicationDeadline | None:
        result = await self.db.execute(
            select(ApplicationDeadline).where(
                ApplicationDeadline.id == deadline_id,
                ApplicationDeadline.application_id == application_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_due_for_reminder(self, *, days_ahead: int = 30) -> list[ApplicationDeadline]:
        """Legacy hook — delegates to email candidate query."""

        today = date.today()
        return await self.list_email_candidates(today=today, days_ahead=days_ahead)

    async def list_email_candidates(
        self, *, today: date, days_ahead: int = 30
    ) -> list[ApplicationDeadline]:
        horizon = today + timedelta(days=days_ahead)
        result = await self.db.execute(
            select(ApplicationDeadline)
            .join(Application, ApplicationDeadline.application_id == Application.id)
            .join(User, Application.user_id == User.id)
            .options(
                joinedload(ApplicationDeadline.application).joinedload(Application.user),
            )
            .where(
                ApplicationDeadline.is_completed.is_(False),
                ApplicationDeadline.due_date >= today,
                ApplicationDeadline.due_date <= horizon,
                User.deadline_email_reminders_enabled.is_(True),
                User.is_active.is_(True),
            )
        )
        return list(result.scalars().unique().all())

    async def list_for_user_applications(
        self, user_id: UUID, *, today: date, days_ahead: int = 90
    ) -> list[ApplicationDeadline]:
        horizon = today + timedelta(days=days_ahead)
        result = await self.db.execute(
            select(ApplicationDeadline)
            .join(Application, ApplicationDeadline.application_id == Application.id)
            .where(
                Application.user_id == user_id,
                ApplicationDeadline.is_completed.is_(False),
                ApplicationDeadline.due_date >= today,
                ApplicationDeadline.due_date <= horizon,
            )
            .order_by(ApplicationDeadline.due_date)
        )
        return list(result.scalars().all())

    async def count_upcoming(self) -> int:
        today = date.today()
        return (
            await self.db.scalar(
                select(func.count())
                .select_from(ApplicationDeadline)
                .where(
                    ApplicationDeadline.is_completed.is_(False),
                    ApplicationDeadline.due_date >= today,
                )
            )
            or 0
        )
