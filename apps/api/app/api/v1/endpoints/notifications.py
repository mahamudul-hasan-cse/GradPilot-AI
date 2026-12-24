"""Notification preferences and public unsubscribe."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_active_user
from app.core.email_delivery import email_delivery_limited
from app.db.session import get_db
from app.models.user import User
from app.schemas.notifications import (
    DeadlineEmailPreferencesResponse,
    DeadlineEmailPreferencesUpdate,
    DeadlineReminderPreviewItem,
    UnsubscribeResponse,
)
from app.services.application_workspace.deadline_reminder_service import DeadlineReminderService

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("/deadline-email-preferences", response_model=DeadlineEmailPreferencesResponse)
async def get_deadline_email_preferences(
    current_user: User = Depends(get_current_active_user),
) -> DeadlineEmailPreferencesResponse:
    return DeadlineEmailPreferencesResponse(
        deadline_email_reminders_enabled=current_user.deadline_email_reminders_enabled,
        email_delivery_limited=email_delivery_limited(),
    )


@router.patch("/deadline-email-preferences", response_model=DeadlineEmailPreferencesResponse)
async def update_deadline_email_preferences(
    data: DeadlineEmailPreferencesUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> DeadlineEmailPreferencesResponse:
    service = DeadlineReminderService(db)
    updated = await service.set_opt_in(current_user, enabled=data.deadline_email_reminders_enabled)
    return DeadlineEmailPreferencesResponse(
        deadline_email_reminders_enabled=updated.deadline_email_reminders_enabled,
        email_delivery_limited=email_delivery_limited(),
    )


@router.get("/deadline-reminders/preview", response_model=list[DeadlineReminderPreviewItem])
async def preview_my_deadline_reminders(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[DeadlineReminderPreviewItem]:
    """Upcoming reminder sends for the authenticated user only (no cross-user data)."""

    service = DeadlineReminderService(db)
    rows = await service.preview_for_user(current_user)
    return [DeadlineReminderPreviewItem.model_validate(row) for row in rows]


@router.post("/unsubscribe", response_model=UnsubscribeResponse)
async def unsubscribe_deadline_emails(
    token: str = Query(min_length=16, max_length=128),
    db: AsyncSession = Depends(get_db),
) -> UnsubscribeResponse:
    service = DeadlineReminderService(db)
    ok = await service.unsubscribe_by_token(token.strip())
    if not ok:
        return UnsubscribeResponse(success=False, message="Invalid or expired unsubscribe link.")
    return UnsubscribeResponse(success=True, message="You have been unsubscribed from deadline reminder emails.")