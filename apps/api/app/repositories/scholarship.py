from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.scholarship import Scholarship
from app.repositories.base import BaseRepository
from app.services.scholarship_recommendation.eligibility import (
    canonical_degree_level,
    scholarship_is_match_candidate,
)
from app.services.scholarship_verification import scholarship_sort_key, scholarship_status


class ScholarshipRepository(BaseRepository[Scholarship]):
    def __init__(self, db: AsyncSession):
        super().__init__(db, Scholarship)

    async def list_visible(
        self,
        *,
        country: str | None = None,
        query: str | None = None,
        include_expired: bool = False,
        reference: date | None = None,
    ) -> list[Scholarship]:
        """Every row the scholarships page shows, in display order.

        Status depends on today's date, so it is worked out here rather than in SQL.
        That keeps the page, its total and the public count on one rule.
        """
        stmt = select(Scholarship).where(Scholarship.is_active.is_(True))
        if country:
            stmt = stmt.where(Scholarship.country.ilike(f"%{country}%"))
        if query:
            stmt = stmt.where(
                or_(
                    Scholarship.title.ilike(f"%{query}%"),
                    Scholarship.provider.ilike(f"%{query}%"),
                )
            )
        rows = (await self.db.execute(stmt)).scalars().all()
        visible = [
            row for row in rows if include_expired or scholarship_status(row, reference=reference) != "closed"
        ]
        return sorted(visible, key=lambda row: scholarship_sort_key(row, reference=reference))

    async def get_candidates_for_matching(
        self,
        *,
        country: str | None = None,
        degree_level: str | None = None,
        limit: int = 5000,
    ) -> list[Scholarship]:
        """Fetch active scholarships with indexed pre-filters for efficient batch scoring."""
        stmt = select(Scholarship).where(Scholarship.is_active.is_(True))

        if country:
            stmt = stmt.where(
                or_(
                    Scholarship.country.ilike(f"%{country}%"),
                    Scholarship.country.is_(None),
                )
            )
        canonical_degree = canonical_degree_level(degree_level)
        if canonical_degree:
            stmt = stmt.where(
                or_(
                    Scholarship.degree_level.ilike(f"%{canonical_degree}%"),
                    Scholarship.degree_level.is_(None),
                )
            )

        stmt = stmt.order_by(Scholarship.deadline.asc().nullslast()).limit(limit)
        result = await self.db.execute(stmt)
        return [row for row in result.scalars().all() if scholarship_is_match_candidate(row)]

    async def count_active(self) -> int:
        result = await self.db.scalar(
            select(func.count()).select_from(Scholarship).where(Scholarship.is_active.is_(True))
        )
        return result or 0
