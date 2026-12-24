"""Scholarship round status, data freshness, and catalogue validation."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

DeadlineStatus = Literal["open", "upcoming", "expected", "unannounced", "closed"]
ScholarshipStatus = Literal["open", "upcoming", "not_announced", "closed"]

STATUS_ORDER: dict[str, int] = {"open": 0, "upcoming": 1, "not_announced": 2, "closed": 3}

STALE_CHECK_DAYS = 90


class ScholarshipRecord(BaseModel):
    """Validated values for one scholarship row in the reviewed catalogue."""

    model_config = ConfigDict(extra="forbid")

    external_id: str = Field(min_length=3, max_length=255)
    title: str = Field(min_length=3, max_length=500)
    provider: str = Field(min_length=1, max_length=255)
    country: str | None = Field(default=None, max_length=100)
    amount: Decimal | None = None
    currency: str = Field(max_length=10)
    description: str | None = None
    eligibility: str | None = None
    deadline: date | None = None
    opens_on: date | None = None
    opens_text: str | None = Field(default=None, max_length=120)
    dates_vary_by: str | None = Field(default=None, max_length=50)
    status_until: date | None = None
    dates_note: str | None = None
    application_url: str | None = Field(default=None, max_length=500)
    source_url: str = Field(max_length=1000)
    last_checked_at: datetime
    deadline_status: DeadlineStatus
    degree_level: str | None = Field(default=None, max_length=50)
    funding_type: str | None = None
    minimum_gpa: Decimal | None = None
    minimum_ielts: Decimal | None = None
    research_required: bool = False
    work_experience_required_years: int | None = None
    eligible_nationalities: list[str] | None = None
    eligible_majors: list[str] | None = None
    is_active: bool = True

    @field_validator("source_url", "application_url")
    @classmethod
    def must_be_http_url(cls, value: str | None) -> str | None:
        if value is not None:
            HttpUrl(value)
        return value

    @field_validator("last_checked_at")
    @classmethod
    def normalize_checked_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value

    @model_validator(mode="after")
    def dates_must_be_honest(self) -> ScholarshipRecord:
        if self.deadline_status == "unannounced" and (self.deadline or self.opens_on):
            raise ValueError("unannounced entries must not include a guessed date")
        if self.dates_vary_by and self.deadline:
            raise ValueError("entries whose dates vary must not store one example date as the deadline")
        if self.opens_on and self.deadline and self.opens_on > self.deadline:
            raise ValueError("opens_on must not be after the deadline")
        return self


def reference_today(reference: date | None = None) -> date:
    return reference or datetime.now(timezone.utc).date()


def is_deadline_passed(deadline: date | None, *, reference: date | None = None) -> bool:
    if deadline is None:
        return False
    return deadline < reference_today(reference)


def compute_is_expired(
    *,
    deadline: date | None,
    deadline_status: DeadlineStatus | str | None,
    reference: date | None = None,
) -> bool:
    if deadline_status == "closed":
        return True
    if deadline_status == "unannounced":
        return False
    return is_deadline_passed(deadline, reference=reference)


def compute_is_stale(
    last_checked_at: datetime | None,
    *,
    reference: datetime | None = None,
    stale_days: int = STALE_CHECK_DAYS,
) -> bool:
    if last_checked_at is None:
        return True
    ref = reference or datetime.now(timezone.utc)
    checked = last_checked_at
    if checked.tzinfo is None:
        checked = checked.replace(tzinfo=timezone.utc)
    age_days = (ref - checked).days
    return age_days > stale_days


def round_has_ended(scholarship: Any, *, reference: date | None = None) -> bool:
    """True once the last date we know for this round has passed."""
    last_day = getattr(scholarship, "deadline", None) or getattr(scholarship, "status_until", None)
    return is_deadline_passed(last_day, reference=reference)


def scholarship_status(scholarship: Any, *, reference: date | None = None) -> ScholarshipStatus:
    """Status on the day it is viewed. The stored status is only the starting point.

    A reviewed row whose round has ended becomes ``not_announced``. A row nobody has
    checked against an official page stays ``closed``, so old seed dates never resurface.
    """
    today = reference_today(reference)
    stored = getattr(scholarship, "deadline_status", None)
    checked_at = getattr(scholarship, "last_checked_at", None)
    if stored == "closed":
        return "closed"
    if round_has_ended(scholarship, reference=today):
        return "not_announced" if checked_at else "closed"
    if stored == "unannounced":
        return "not_announced"

    opens_on = getattr(scholarship, "opens_on", None)
    if opens_on and opens_on > today:
        return "upcoming"
    if stored in ("upcoming", "expected") and not opens_on:
        return "upcoming"

    last_day = getattr(scholarship, "deadline", None) or getattr(scholarship, "status_until", None)
    if last_day is None:
        # With no closing date to go by, "open" is only as good as the last check.
        checked_today = datetime(today.year, today.month, today.day, tzinfo=timezone.utc)
        if compute_is_stale(checked_at, reference=checked_today):
            return "not_announced"
    return "open"


def format_day(value: date) -> str:
    return f"{value.day} {value:%b %Y}"


def scholarship_status_label(scholarship: Any, *, reference: date | None = None) -> str:
    status = scholarship_status(scholarship, reference=reference)
    deadline = getattr(scholarship, "deadline", None)
    varies_by = getattr(scholarship, "dates_vary_by", None)
    if status == "open":
        if varies_by:
            return f"Open · deadlines vary by {varies_by}"
        if deadline:
            return f"Open · closes {format_day(deadline)}"
        return "Open · closing date not published"
    if status == "upcoming":
        opens_text = getattr(scholarship, "opens_text", None)
        opens_on = getattr(scholarship, "opens_on", None)
        if opens_text:
            return f"Opens {opens_text}"
        if varies_by:
            return f"Opening soon · dates vary by {varies_by}"
        if opens_on:
            return f"Opens {format_day(opens_on)}"
        return "Upcoming · dates not published"
    if status == "closed":
        return f"Closed {format_day(deadline)}" if deadline else "Closed"
    return "Dates not announced"


def scholarship_sort_key(scholarship: Any, *, reference: date | None = None) -> tuple[int, date, str]:
    """Open, then upcoming, then not announced; soonest date first within each group."""
    status = scholarship_status(scholarship, reference=reference)
    next_day: date | None = None
    if status == "open":
        next_day = getattr(scholarship, "deadline", None) or getattr(scholarship, "status_until", None)
    elif status == "upcoming":
        next_day = getattr(scholarship, "opens_on", None) or getattr(scholarship, "status_until", None)
    return STATUS_ORDER[status], next_day or date.max, scholarship.title.lower()
