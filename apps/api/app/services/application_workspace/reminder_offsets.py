"""Shared deadline reminder timing (14, 7, and 1 days before due date)."""

from __future__ import annotations

from datetime import date, timedelta

STANDARD_REMINDER_OFFSETS: tuple[int, ...] = (14, 7, 1)


def _offsets_sent_list(raw: list | None) -> list[int]:
    if not raw:
        return []
    return [int(x) for x in raw]


def offsets_due_today(
    *,
    due_date: date,
    offsets_sent: list | None,
    today: date,
    is_completed: bool,
) -> list[int]:
    """Return standard offsets that should fire today and have not been sent yet."""

    if is_completed or due_date < today:
        return []
    sent = set(_offsets_sent_list(offsets_sent))
    due: list[int] = []
    for offset in STANDARD_REMINDER_OFFSETS:
        if offset in sent:
            continue
        reminder_day = due_date - timedelta(days=offset)
        if today == reminder_day:
            due.append(offset)
    return due


def merge_offset_sent(existing: list | None, offset: int) -> list[int]:
    merged = set(_offsets_sent_list(existing))
    merged.add(offset)
    return sorted(merged, reverse=True)