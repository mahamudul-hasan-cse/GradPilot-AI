from __future__ import annotations

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.scholarship import Scholarship
from app.repositories.scholarship import ScholarshipRepository
from app.schemas.common import PaginatedResponse
from app.schemas.scholarship import ScholarshipResponse


class ScholarshipService:
    def __init__(self, db: AsyncSession):
        self.scholarship_repo = ScholarshipRepository(db)

    async def search_scholarships(
        self,
        *,
        country: str | None = None,
        query: str | None = None,
        include_expired: bool = False,
        skip: int = 0,
        limit: int = 20,
    ) -> PaginatedResponse[ScholarshipResponse]:
        scholarships = await self.scholarship_repo.search(
            country=country,
            query=query,
            include_expired=include_expired,
            skip=skip,
            limit=limit,
        )
        items = [ScholarshipResponse.model_validate(s) for s in scholarships]

        total = await self.scholarship_repo.count_listing(
            country=country,
            query=query,
            include_expired=include_expired,
        )

        return PaginatedResponse(
            items=items,
            total=total,
            skip=skip,
            limit=limit,
        )

    async def get_scholarship(self, scholarship_id: UUID) -> ScholarshipResponse:
        scholarship = await self.scholarship_repo.get_by_id(scholarship_id)
        if scholarship is None or not scholarship.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Scholarship not found",
            )
        return ScholarshipResponse.model_validate(scholarship)

    async def get_scholarship_model(self, scholarship_id: UUID) -> Scholarship:
        scholarship = await self.scholarship_repo.get_by_id(scholarship_id)
        if scholarship is None or not scholarship.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Scholarship not found",
            )
        return scholarship
