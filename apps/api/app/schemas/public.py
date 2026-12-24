from pydantic import BaseModel, EmailStr, Field


class CatalogStatsResponse(BaseModel):
    universities: int
    scholarships: int
    open_scholarships: int
    source: str


class WaitlistSignupRequest(BaseModel):
    email: EmailStr
    plan_id: str = Field(min_length=1, max_length=64)
    consent: bool
    source: str | None = Field(default=None, max_length=64)


class WaitlistSignupResponse(BaseModel):
    status: str
    message: str


class PublicAnalyticsRequest(BaseModel):
    event: str = Field(min_length=1, max_length=64)
    page_path: str | None = Field(default=None, max_length=512)
    visitor_key: str | None = Field(default=None, max_length=64)


class ProductFeedbackRequest(BaseModel):
    message: str = Field(min_length=3, max_length=2000)
    category: str = Field(default="general", max_length=64)
    page_path: str | None = Field(default=None, max_length=512)
    visitor_key: str | None = Field(default=None, max_length=64)