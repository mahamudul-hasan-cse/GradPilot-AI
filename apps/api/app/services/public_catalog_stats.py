"""Catalog counts shown on marketing pages — database when available, seed otherwise."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.university import University
from app.repositories.scholarship import ScholarshipRepository

# Universities from scripts/seed_universities_scholarships.py; scholarships shown from
# app/data/scholarship_catalogue.json.
SEED_UNIVERSITY_COUNT = 36
SEED_SCHOLARSHIP_COUNT = 49


async def get_catalog_stats(db: AsyncSession) -> dict[str, int | str]:
    try:
        uni = await db.scalar(select(func.count()).select_from(University))
        uni_count = int(uni or 0)
        schol_count = len(await ScholarshipRepository(db).list_visible())
        if uni_count > 0 or schol_count > 0:
            return {
                "universities": uni_count,
                "scholarships": schol_count,
                "source": "database",
            }
    except Exception:
        pass
    return {
        "universities": SEED_UNIVERSITY_COUNT,
        "scholarships": SEED_SCHOLARSHIP_COUNT,
        "source": "seed",
    }