from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product_feedback import ProductFeedback
from app.repositories.base import BaseRepository


class ProductFeedbackRepository(BaseRepository[ProductFeedback]):
    def __init__(self, db: AsyncSession):
        super().__init__(db, ProductFeedback)