"""Helpers for scholarship data freshness, deadlines, and import validation."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator, model_validator

DeadlineStatus = Literal["open", "closed", "unannounced", "expected"]

STALE_CHECK_DAYS = 90

REQUIRED_IMPORT_FIELDS = (
    "external_id",
    "title",
    "provider",
    "source_url",
    "last_checked_at",
    "deadline_status",
)


class VerifiedScholarshipRecord(BaseModel):
    """Validated shape for idempotent scholarship imports."""

    external_id: str = Field(min_length=3, max_length=255)
    title: str = Field(min_length=3, max_length=500)
    provider: str = Field(min_length=1, max_length=255)
    country: str | None = None
    amount: Decimal | None = None
    currency: str | None = "USD"
    description: str | None = None
    eligibility: str | None = None
    deadline: date | None = None
    application_url: str | None = None
    source_url: str
    last_checked_at: datetime
    deadline_status: DeadlineStatus
    degree_level: str | None = None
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
        if value is None:
            return value
        HttpUrl(value)
        return value

    @field_validator("last_checked_at")
    @classmethod
    def normalize_checked_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value

    @model_validator(mode="after")
    def unannounced_must_not_guess_deadline(self) -> VerifiedScholarshipRecord:
        if self.deadline_status == "unannounced" and self.deadline is not None:
            raise ValueError("unannounced entries must not include a guessed deadline")
        return self


def reference_today(reference: date | None = None) -> date:
    return reference or date.today()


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


def listing_is_visible(
    *,
    is_active: bool,
    deadline: date | None,
    deadline_status: DeadlineStatus | str | None,
    include_expired: bool,
    reference: date | None = None,
) -> bool:
    if not is_active and not include_expired:
        return False
    if include_expired:
        return True
    if deadline_status == "closed":
        return False
    if not is_active:
        return False
    return not is_deadline_passed(deadline, reference=reference)


def validate_import_records(records: list[dict[str, Any]]) -> list[VerifiedScholarshipRecord]:
    seen: set[str] = set()
    validated: list[VerifiedScholarshipRecord] = []
    for raw in records:
        model = VerifiedScholarshipRecord.model_validate(raw)
        if model.external_id in seen:
            raise ValueError(f"duplicate external_id: {model.external_id}")
        seen.add(model.external_id)
        validated.append(model)
    return validated