#!/usr/bin/env python3
"""Idempotent import of verified scholarship records.

Preserves existing rows (and application FKs) by upserting on external_id.
Legacy seed rows without external_id are deactivated, not deleted.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.verified_scholarships import VERIFIED_SCHOLARSHIPS
from app.db.session import AsyncSessionLocal
from app.models.scholarship import Scholarship
from app.services.scholarship_verification import validate_import_records


async def upsert_verified(session: AsyncSession, dry_run: bool = False) -> dict[str, int]:
    records = validate_import_records(VERIFIED_SCHOLARSHIPS)
    stats = {"inserted": 0, "updated": 0, "legacy_deactivated": 0}

    verified_ids = {r.external_id for r in records}

    for record in records:
        payload = record.model_dump()
        external_id = payload.pop("external_id")
        existing = await session.scalar(
            select(Scholarship).where(Scholarship.external_id == external_id)
        )
        if existing:
            for key, value in payload.items():
                setattr(existing, key, value)
            existing.external_id = external_id
            stats["updated"] += 1
        else:
            session.add(Scholarship(id=uuid4(), external_id=external_id, **payload))
            stats["inserted"] += 1

    legacy_stmt = select(Scholarship).where(
        or_(
            Scholarship.external_id.is_(None),
            Scholarship.external_id.not_in(verified_ids),
        )
    )
    legacy_result = await session.execute(legacy_stmt)
    for legacy in legacy_result.scalars():
        if legacy.is_active:
            if not dry_run:
                legacy.is_active = False
                if legacy.deadline_status not in ("unannounced", "expected", "closed"):
                    legacy.deadline_status = "closed"
            stats["legacy_deactivated"] += 1

    if dry_run:
        await session.rollback()
    else:
        await session.commit()
    return stats


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Validate and simulate without committing")
    args = parser.parse_args()

    # Fail fast on invalid dataset
    validate_import_records(VERIFIED_SCHOLARSHIPS)

    async with AsyncSessionLocal() as session:
        stats = await upsert_verified(session, dry_run=args.dry_run)
    mode = "DRY RUN" if args.dry_run else "COMMITTED"
    print(f"[{mode}] inserted={stats['inserted']} updated={stats['updated']} legacy_deactivated={stats['legacy_deactivated']}")


if __name__ == "__main__":
    asyncio.run(main())