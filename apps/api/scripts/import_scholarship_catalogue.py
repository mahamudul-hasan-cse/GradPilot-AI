#!/usr/bin/env python3
"""Update the scholarships table from app/data/scholarship_catalogue.json.

Prints every insert, update and hide. Nothing is saved unless --apply is given.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db.session import AsyncSessionLocal, engine
from app.repositories.scholarship import ScholarshipRepository
from app.services.scholarship_catalogue import load_catalogue, sync_catalogue
from app.services.scholarship_verification import scholarship_status


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="show the changes without saving (the default)")
    mode.add_argument("--apply", action="store_true", help="save the changes")
    args = parser.parse_args()

    engine.echo = False
    entries = load_catalogue()
    async with AsyncSessionLocal() as session:
        report = await sync_catalogue(session, entries)
        statuses = [scholarship_status(row) for row in await ScholarshipRepository(session).list_visible()]
        if args.apply:
            await session.commit()
        else:
            await session.rollback()

    sections = [
        ("INSERT", report.inserted),
        ("UPDATE", report.updated),
        ("HIDE", report.hidden),
        ("MOVE", report.moved),
        ("LEFT ALONE (not in the catalogue)", report.unmanaged),
    ]
    for name, lines in sections:
        for line in lines:
            print(f"{name}  {line}")

    print(
        f"\n[{'APPLIED' if args.apply else 'DRY RUN, nothing saved'}] "
        f"insert={len(report.inserted)} update={len(report.updated)} hide={len(report.hidden)} "
        f"move={len(report.moved)} unchanged={len(report.unchanged)} left_alone={len(report.unmanaged)}"
    )
    print(
        f"Page would show {len(statuses)}: open={statuses.count('open')} "
        f"upcoming={statuses.count('upcoming')} not_announced={statuses.count('not_announced')}"
    )


if __name__ == "__main__":
    asyncio.run(main())
