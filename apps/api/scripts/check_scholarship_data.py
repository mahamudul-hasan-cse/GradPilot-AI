#!/usr/bin/env python3
"""Flag scholarship records with passed deadlines, dead links, or stale last-checked dates."""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models.scholarship import Scholarship
from app.services.scholarship_verification import (
    STALE_CHECK_DAYS,
    compute_is_expired,
    compute_is_stale,
    is_deadline_passed,
)


async def check_deadlines(session, reference: date) -> list[str]:
    issues: list[str] = []
    rows = (await session.execute(select(Scholarship))).scalars().all()
    for row in rows:
        if row.is_active and is_deadline_passed(row.deadline, reference=reference):
            if row.deadline_status not in ("unannounced", "expected", "closed"):
                issues.append(
                    f"ACTIVE_PAST_DEADLINE id={row.id} external_id={row.external_id} deadline={row.deadline}"
                )
        if compute_is_expired(deadline=row.deadline, deadline_status=row.deadline_status, reference=reference):
            if row.is_active and row.deadline_status == "closed":
                issues.append(f"ACTIVE_CLOSED id={row.id} external_id={row.external_id}")
    return issues


async def check_stale(session, reference: datetime, stale_days: int) -> list[str]:
    issues: list[str] = []
    rows = (await session.execute(select(Scholarship).where(Scholarship.is_active.is_(True)))).scalars().all()
    for row in rows:
        if compute_is_stale(row.last_checked_at, reference=reference, stale_days=stale_days):
            issues.append(
                f"STALE id={row.id} external_id={row.external_id} last_checked_at={row.last_checked_at}"
            )
    return issues


async def check_urls(session, timeout: float, limit: int) -> list[str]:
    issues: list[str] = []
    rows = (
        await session.execute(
            select(Scholarship)
            .where(Scholarship.is_active.is_(True))
            .where(Scholarship.source_url.is_not(None))
            .limit(limit)
        )
    ).scalars().all()
    async with httpx.AsyncClient(follow_redirects=True, timeout=timeout) as client:
        for row in rows:
            url = row.source_url
            if not url:
                continue
            try:
                response = await client.head(url)
                if response.status_code >= 400:
                    response = await client.get(url)
                if response.status_code >= 400:
                    issues.append(
                        f"DEAD_LINK id={row.id} status={response.status_code} url={url}"
                    )
            except httpx.HTTPError as exc:
                issues.append(f"DEAD_LINK id={row.id} error={exc!s} url={url}")
    return issues


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-url-check", action="store_true")
    parser.add_argument("--stale-days", type=int, default=STALE_CHECK_DAYS)
    parser.add_argument("--url-limit", type=int, default=20)
    args = parser.parse_args()

    today = date.today()
    now = datetime.now(timezone.utc)
    issues: list[str] = []

    async with AsyncSessionLocal() as session:
        issues.extend(await check_deadlines(session, today))
        issues.extend(await check_stale(session, now, args.stale_days))
        if not args.skip_url_check:
            issues.extend(await check_urls(session, timeout=15.0, limit=args.url_limit))

    if issues:
        print(f"Found {len(issues)} issue(s):")
        for line in issues:
            print(line)
        return 1
    print("No scholarship data issues found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))