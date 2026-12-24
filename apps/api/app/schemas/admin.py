from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.scholarship import ScholarshipResponse
from app.services.scholarship_verification import DeadlineStatus, ScholarshipStatus

UserRole = Literal["student", "admin"]


class AdminOverviewResponse(BaseModel):
    users_total: int
    users_active: int
    applications_total: int
    scholarships_total: int
    scholarships_open: int


class AdminUserListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    is_verified: bool
    created_at: datetime


class AdminProfileSummary(BaseModel):
    nationality: str | None = None
    current_country: str | None = None
    education_level: str | None = None
    field_of_study: str | None = None
    target_countries: list[str] | None = None
    target_degree: str | None = None
    updated_at: datetime | None = None


class AdminUserDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    is_verified: bool
    created_at: datetime
    updated_at: datetime
    profile: AdminProfileSummary | None = None
    application_count: int = 0
    last_activity_at: datetime | None = None


class AdminUserUpdate(BaseModel):
    is_active: bool | None = None
    role: UserRole | None = None


class AdminScholarshipListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    provider: str
    country: str | None
    deadline: date | None
    opens_on: date | None = None
    deadline_status: str | None = None
    is_active: bool
    created_at: datetime
    status: ScholarshipStatus
    status_label: str


class AdminScholarshipDetailResponse(ScholarshipResponse):
    status_until: date | None = None
    updated_at: datetime


class AdminScholarshipUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=500)
    provider: str | None = Field(default=None, min_length=1, max_length=255)
    deadline: date | None = None
    opens_on: date | None = None
    opens_text: str | None = Field(default=None, max_length=120)
    dates_vary_by: str | None = Field(default=None, max_length=50)
    status_until: date | None = None
    dates_note: str | None = None
    deadline_status: DeadlineStatus | None = None
    is_active: bool | None = None