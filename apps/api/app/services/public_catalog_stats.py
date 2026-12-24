"""Catalog counts shown on marketing pages — the same rows students see by default."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.university import University
from app.repositories.scholarship import ScholarshipRepository
from app.services.scholarship_verification import scholarship_status


async def get_catalog_stats(db: AsyncSession) -> dict[str, int | str]:
    universities = await db.scalar(
        select(func.count()).select_from(University).where(University.is_active.is_(True))
    )
    scholarships = await ScholarshipRepository(db).list_visible()
    return {
        "universities": int(universities or 0),
        "scholarships": len(scholarships),
        "open_scholarships": sum(scholarship_status(row) == "open" for row in scholarships),
        "source": "database",
    }
