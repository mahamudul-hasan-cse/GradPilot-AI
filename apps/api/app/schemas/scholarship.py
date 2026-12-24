from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.services.scholarship_verification import (
    STALE_CHECK_DAYS,
    ScholarshipStatus,
    compute_is_expired,
    compute_is_stale,
    scholarship_status,
    scholarship_status_label,
)


class ScholarshipResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    provider: str
    country: str | None
    amount: Decimal | None
    currency: str | None
    description: str | None
    eligibility: str | None
    deadline: date | None
    application_url: str | None
    source_url: str | None = None
    last_checked_at: datetime | None = None
    deadline_status: str | None = None
    opens_on: date | None = None
    opens_text: str | None = None
    dates_vary_by: str | None = None
    dates_note: str | None = None
    status_until: date | None = Field(default=None, exclude=True)
    degree_level: str | None = None
    funding_type: str | None = None
    minimum_gpa: Decimal | None = None
    minimum_ielts: Decimal | None = None
    research_required: bool = False
    work_experience_required_years: int | None = None
    eligible_nationalities: list[str] | None = None
    eligible_majors: list[str] | None = None
    is_active: bool
    created_at: datetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def status(self) -> ScholarshipStatus:
        return scholarship_status(self)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def status_label(self) -> str:
        return scholarship_status_label(self)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_expired(self) -> bool:
        return compute_is_expired(
            deadline=self.deadline,
            deadline_status=self.deadline_status,
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_stale(self) -> bool:
        return compute_is_stale(self.last_checked_at, stale_days=STALE_CHECK_DAYS)


class ScholarshipSearchParams(BaseModel):
    country: str | None = None
    query: str | None = None
    include_expired: bool = False
    skip: int = Field(default=0, ge=0)
    limit: int = Field(default=20, ge=1, le=100)