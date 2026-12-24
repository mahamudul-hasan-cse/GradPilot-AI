from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.saved_scholarship_deadline import SavedScholarshipDeadline
from app.models.user import User
from app.repositories.base import BaseRepository


class SavedScholarshipDeadlineRepository(BaseRepository[SavedScholarshipDeadline]):
    def __init__(self, db: AsyncSession):
        super().__init__(db, SavedScholarshipDeadline)

    async def get_for_user(self, user_id: UUID, record_id: UUID) -> SavedScholarshipDeadline | None:
        result = await self.db.execute(
            select(SavedScholarshipDeadline).where(
                SavedScholarshipDeadline.id == record_id,
                SavedScholarshipDeadline.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_user_and_scholarship(
        self, user_id: UUID, scholarship_id: UUID
    ) -> SavedScholarshipDeadline | None:
        result = await self.db.execute(
            select(SavedScholarshipDeadline).where(
                SavedScholarshipDeadline.user_id == user_id,
                SavedScholarshipDeadline.scholarship_id == scholarship_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_user(self, user_id: UUID) -> list[SavedScholarshipDeadline]:
        result = await self.db.execute(
            select(SavedScholarshipDeadline)
            .where(SavedScholarshipDeadline.user_id == user_id)
            .order_by(SavedScholarshipDeadline.due_date)
        )
        return list(result.scalars().all())

    async def list_candidates_for_email(self, *, today: date) -> list[SavedScholarshipDeadline]:
        result = await self.db.execute(
            select(SavedScholarshipDeadline)
            .join(User, SavedScholarshipDeadline.user_id == User.id)
            .options(joinedload(SavedScholarshipDeadline.user))
            .where(
                SavedScholarshipDeadline.is_completed.is_(False),
                SavedScholarshipDeadline.due_date >= today,
                User.deadline_email_reminders_enabled.is_(True),
                User.is_active.is_(True),
            )
        )
        return list(result.scalars().unique().all())