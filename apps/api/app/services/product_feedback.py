from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.product_feedback import ProductFeedback
from app.repositories.product_feedback import ProductFeedbackRepository
from app.schemas.public import ProductFeedbackRequest


class ProductFeedbackService:
    def __init__(self, db: AsyncSession):
        self.repo = ProductFeedbackRepository(db)

    async def submit(self, data: ProductFeedbackRequest, *, user_id=None) -> None:
        if not settings.public_feedback_enabled:
            return

        message = data.message.strip()
        if not message:
            return

        await self.repo.create(
            ProductFeedback(
                category=data.category[:64],
                message=message,
                page_path=data.page_path,
                user_id=user_id,
            )
        )