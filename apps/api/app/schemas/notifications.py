from pydantic import BaseModel, Field


class DeadlineEmailPreferencesResponse(BaseModel):
    deadline_email_reminders_enabled: bool
    email_delivery_limited: bool = False


class DeadlineEmailPreferencesUpdate(BaseModel):
    deadline_email_reminders_enabled: bool


class DeadlineReminderPreviewItem(BaseModel):
    source: str
    id: str
    title: str
    due_date: str
    days_before: int
    application_id: str | None = None


class SavedScholarshipDeadlineResponse(BaseModel):
    id: str
    scholarship_id: str
    title: str
    due_date: str
    is_completed: bool


class UnsubscribeResponse(BaseModel):
    success: bool
    message: str