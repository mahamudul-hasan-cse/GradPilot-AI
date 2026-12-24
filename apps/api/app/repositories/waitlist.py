from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.waitlist_entry import WaitlistEntry
from app.repositories.base import BaseRepository


class WaitlistRepository(BaseRepository[WaitlistEntry]):
    def __init__(self, db: AsyncSession):
        super().__init__(db, WaitlistEntry)

    async def get_by_email_and_plan(self, email: str, plan_id: str) -> WaitlistEntry | None:
        result = await self.db.execute(
            select(WaitlistEntry).where(WaitlistEntry.email == email, WaitlistEntry.plan_id == plan_id)
        )
        return result.scalar_one_or_none()