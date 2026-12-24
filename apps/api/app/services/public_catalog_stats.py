"""Catalog counts shown on marketing pages — the same rows students see by default."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.university import University
from app.repositories.scholarship import ScholarshipRepository


async def get_catalog_stats(db: AsyncSession) -> dict[str, int | str]:
    universities = await db.scalar(
        select(func.count()).select_from(University).where(University.is_active.is_(True))
    )
    open_scholarships = await ScholarshipRepository(db).count_listing()
    return {
        "universities": int(universities or 0),
        "scholarships": open_scholarships,
        "open_scholarships": open_scholarships,
        "source": "database",
    }
