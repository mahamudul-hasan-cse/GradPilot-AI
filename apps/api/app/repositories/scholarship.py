from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.scholarship import Scholarship
from app.repositories.base import BaseRepository
from app.services.scholarship_recommendation.eligibility import canonical_degree_level
from app.services.scholarship_verification import reference_today


class ScholarshipRepository(BaseRepository[Scholarship]):
    def __init__(self, db: AsyncSession):
        super().__init__(db, Scholarship)

    def _listing_filters(
        self,
        stmt,
        *,
        country: str | None = None,
        query: str | None = None,
        include_expired: bool = False,
        reference: date | None = None,
    ):
        today = reference_today(reference)
        if not include_expired:
            stmt = stmt.where(Scholarship.is_active.is_(True))
            stmt = stmt.where(
                or_(
                    Scholarship.deadline_status.is_(None),
                    Scholarship.deadline_status.not_in(["closed"]),
                )
            )
            stmt = stmt.where(
                or_(
                    Scholarship.deadline_status == "unannounced",
                    Scholarship.deadline.is_(None),
                    Scholarship.deadline >= today,
                )
            )
        if country:
            stmt = stmt.where(Scholarship.country.ilike(f"%{country}%"))
        if query:
            stmt = stmt.where(
                or_(
                    Scholarship.title.ilike(f"%{query}%"),
                    Scholarship.provider.ilike(f"%{query}%"),
                )
            )
        return stmt

    async def search(
        self,
        *,
        country: str | None = None,
        query: str | None = None,
        include_expired: bool = False,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Scholarship]:
        stmt = select(Scholarship)
        stmt = self._listing_filters(
            stmt,
            country=country,
            query=query,
            include_expired=include_expired,
        )
        stmt = stmt.order_by(Scholarship.deadline.asc().nullslast()).offset(skip).limit(limit)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def count_listing(
        self,
        *,
        country: str | None = None,
        query: str | None = None,
        include_expired: bool = False,
    ) -> int:
        stmt = select(func.count()).select_from(Scholarship)
        stmt = self._listing_filters(
            stmt,
            country=country,
            query=query,
            include_expired=include_expired,
        )
        result = await self.db.scalar(stmt)
        return result or 0

    async def get_candidates_for_matching(
        self,
        *,
        country: str | None = None,
        degree_level: str | None = None,
        limit: int = 5000,
    ) -> list[Scholarship]:
        """Fetch active scholarships with indexed pre-filters for efficient batch scoring."""
        today = reference_today()
        stmt = select(Scholarship).where(Scholarship.is_active.is_(True))
        stmt = stmt.where(
            or_(
                Scholarship.deadline_status.is_(None),
                Scholarship.deadline_status.not_in(["closed"]),
            )
        )
        stmt = stmt.where(
            or_(
                Scholarship.deadline_status == "unannounced",
                Scholarship.deadline.is_(None),
                Scholarship.deadline >= today,
            )
        )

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
        return list(result.scalars().all())

    async def count_active(self) -> int:
        result = await self.db.scalar(
            select(func.count()).select_from(Scholarship).where(Scholarship.is_active.is_(True))
        )
        return result or 0
