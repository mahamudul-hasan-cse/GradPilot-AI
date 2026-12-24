"""Bring the scholarships table in line with the reviewed catalogue file.

Rows are matched by ``external_id`` and, the first time only, by the title the old seed
script gave them. Matched rows keep their primary key, so saved deadlines and applications
stay attached. Nothing is ever deleted.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.saved_scholarship_deadline import SavedScholarshipDeadline
from app.models.scholarship import Scholarship
from app.services.scholarship_verification import ScholarshipRecord

CATALOGUE_PATH = Path(__file__).resolve().parents[1] / "data" / "scholarship_catalogue.json"


@dataclass
class CatalogueEntry:
    action: str
    external_id: str
    values: dict[str, Any]
    match_title: str | None = None
    reason: str | None = None
    merge_into: str | None = None


@dataclass
class ImportReport:
    inserted: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    hidden: list[str] = field(default_factory=list)
    moved: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    unmanaged: list[str] = field(default_factory=list)


def load_catalogue(path: Path = CATALOGUE_PATH) -> list[CatalogueEntry]:
    """Parse and validate the whole file before anything touches the database."""
    data = json.loads(path.read_text(encoding="utf-8"))
    entries: list[CatalogueEntry] = []
    for raw in data["scholarships"]:
        if raw["action"] == "show":
            record = ScholarshipRecord(**raw["values"], last_checked_at=data["checked_at"])
            values = record.model_dump()
            entries.append(CatalogueEntry("show", record.external_id, values, raw.get("match_title")))
        elif raw["action"] == "hide":
            checked = ScholarshipRecord(
                external_id=raw["external_id"],
                title=raw["match_title"],
                provider="-",
                currency="USD",
                source_url=raw["source_url"],
                last_checked_at=data["checked_at"],
                deadline_status="closed",
                is_active=False,
            )
            values = checked.model_dump(
                include={"external_id", "source_url", "last_checked_at", "deadline_status", "is_active"}
            )
            entries.append(
                CatalogueEntry(
                    "hide",
                    checked.external_id,
                    values,
                    raw["match_title"],
                    raw["reason"],
                    raw.get("merge_into"),
                )
            )
        else:
            raise ValueError(f"unknown action {raw['action']!r}")

    for label, seen in (
        ("external_id", Counter(e.external_id for e in entries)),
        ("match_title", Counter(e.match_title for e in entries if e.match_title)),
    ):
        repeated = [value for value, count in seen.items() if count > 1]
        if repeated:
            raise ValueError(f"duplicate {label}: {', '.join(repeated)}")
    shown = {e.external_id for e in entries if e.action == "show"}
    for entry in entries:
        if entry.merge_into and entry.merge_into not in shown:
            raise ValueError(f"{entry.external_id} merges into unknown entry {entry.merge_into}")
    return entries


def _find_row(entry: CatalogueEntry, rows: list[Scholarship]) -> Scholarship | None:
    for row in rows:
        if row.external_id == entry.external_id:
            return row
    titles = {entry.match_title, entry.values.get("title")}
    matches = [row for row in rows if row.external_id is None and row.title in titles]
    if len(matches) > 1:
        ids = ", ".join(str(row.id) for row in matches)
        raise ValueError(f"{entry.external_id}: more than one unclaimed row has this title ({ids})")
    return matches[0] if matches else None


def _short(value: Any) -> str:
    text = "none" if value is None else str(value)
    return text if len(text) <= 60 else f"{text[:57]}..."


def _apply(row: Scholarship, values: dict[str, Any]) -> list[str]:
    changes = []
    for name, new in values.items():
        old = getattr(row, name)
        if old != new:
            changes.append(f"{name}: {_short(old)} -> {_short(new)}")
            setattr(row, name, new)
    return changes


async def _move_references(session: AsyncSession, source: Scholarship, target: Scholarship) -> list[str]:
    """Point applications and saved deadlines at the surviving row.

    A student who saved both rows keeps both records: moving the second would break the
    one-per-student rule, and deleting it would throw away something they saved.
    """
    lines = []
    applications = await session.execute(
        update(Application)
        .where(Application.scholarship_id == source.id)
        .values(scholarship_id=target.id)
        .execution_options(synchronize_session=False)
    )
    if applications.rowcount:
        lines.append(f"{applications.rowcount} application(s) from {source.title} to {target.title}")

    already_saved = select(SavedScholarshipDeadline.user_id).where(
        SavedScholarshipDeadline.scholarship_id == target.id
    )
    saved = await session.execute(
        update(SavedScholarshipDeadline)
        .where(
            SavedScholarshipDeadline.scholarship_id == source.id,
            SavedScholarshipDeadline.user_id.not_in(already_saved),
        )
        .values(scholarship_id=target.id)
        .execution_options(synchronize_session=False)
    )
    if saved.rowcount:
        lines.append(f"{saved.rowcount} saved deadline(s) from {source.title} to {target.title}")
    return lines


async def sync_catalogue(session: AsyncSession, entries: list[CatalogueEntry]) -> ImportReport:
    """Apply the catalogue to the session. The caller decides whether to commit."""
    report = ImportReport()
    rows = list((await session.execute(select(Scholarship).order_by(Scholarship.title))).scalars().all())
    by_external_id: dict[str, Scholarship] = {}

    for entry in entries:
        row = _find_row(entry, rows)
        if row is None:
            if entry.action == "hide":
                report.unchanged.append(f"{entry.match_title}: not in this database")
                continue
            row = Scholarship(id=uuid4(), **entry.values)
            session.add(row)
            report.inserted.append(f"{row.title} [{entry.external_id}]")
        else:
            old_title, was_active = row.title, row.is_active
            changes = _apply(row, entry.values)
            line = f"{old_title} [{row.id}]"
            if not changes:
                report.unchanged.append(line)
            elif entry.action == "hide" and was_active:
                report.hidden.append(f"{line}\n      {entry.reason}")
            else:
                report.updated.append("\n      ".join([line, *changes]))
        by_external_id[entry.external_id] = row

    await session.flush()
    for entry in entries:
        if entry.merge_into and entry.external_id in by_external_id:
            report.moved.extend(
                await _move_references(
                    session, by_external_id[entry.external_id], by_external_id[entry.merge_into]
                )
            )

    managed = {row.id for row in by_external_id.values()}
    report.unmanaged = [
        f"{row.title} [{row.id}] {'shown' if row.is_active else 'hidden'}" for row in rows if row.id not in managed
    ]
    return report
