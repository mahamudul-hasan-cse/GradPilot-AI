from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.analytics_event import ALLOWED_PUBLIC_ANALYTICS_EVENTS, AnalyticsEvent
from app.repositories.analytics_event import AnalyticsEventRepository
from app.schemas.public import PublicAnalyticsRequest


class PublicAnalyticsService:
    def __init__(self, db: AsyncSession):
        self.repo = AnalyticsEventRepository(db)

    async def record(self, data: PublicAnalyticsRequest) -> None:
        if not settings.public_analytics_enabled:
            return
        if data.event not in ALLOWED_PUBLIC_ANALYTICS_EVENTS:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unsupported analytics event")

        visitor_key = data.visitor_key.strip()[:64] if data.visitor_key else None
        await self.repo.create(
            AnalyticsEvent(
                event_name=data.event,
                page_path=data.page_path,
                visitor_key=visitor_key,
            )
        )