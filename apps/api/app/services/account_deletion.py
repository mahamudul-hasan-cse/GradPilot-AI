"""Permanently delete one user account and everything linked to it."""

from __future__ import annotations

import asyncio
import json
import logging
from uuid import UUID

import redis.asyncio as redis
from fastapi import HTTPException, status
from sqlalchemy import Delete, delete, func, or_, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.email import normalize_email
from app.core.rate_limit import get_rate_limiter
from app.core.security import verify_password
from app.models import (
    AIUsageEvent,
    Application,
    ApplicationActivity,
    ApplicationDeadline,
    ApplicationDocument,
    ApplicationNote,
    ApplicationTask,
    ChatSession,
    DocumentProcessingJob,
    DocumentUpload,
    PasswordResetToken,
    PlannerHistory,
    PlannerNotification,
    PlannerSchedule,
    PlannerTask,
    ProductFeedback,
    ProfileAnalysis,
    RecommendationHistory,
    SavedScholarshipDeadline,
    ScholarshipRecommendationHistory,
    SOPCollaborationSession,
    SOPComment,
    SOPDocument,
    SOPFeedback,
    SOPHistory,
    SOPVersion,
    StudentDigitalTwin,
    StudentProfile,
    TwinEvent,
    TwinTimelineEntry,
    User,
    WaitlistEntry,
)
from app.repositories.document_intelligence import DocumentUploadRepository
from app.schemas.auth import AccountDeletionRequest
from app.services.ai_planner.service import PlannerService
from app.services.digital_twin.event_bus import EventBus
from app.services.document_intelligence.queue import QUEUE_KEY
from app.services.document_intelligence.service import purge_user_files
from app.services.knowledge.memory.conversation_memory import ConversationMemory
from app.services.recommendation.cache import RecommendationCache

logger = logging.getLogger(__name__)

WRONG_PASSWORD_MESSAGE = "Current password is incorrect."
FILES_NOT_REMOVED_MESSAGE = (
    "We could not remove all of your uploaded files, so your account has not been deleted. "
    "Some files may already be gone. Please try again in a few minutes."
)
ACCOUNT_BUSY_MESSAGE = (
    "Your account is still finishing another task, so nothing was deleted. Please try again in a minute."
)

_LOCK_TIMEOUT = "10s"
_LOCK_NOT_AVAILABLE = "55P03"
_DEADLOCK_DETECTED = "40P01"


def account_delete_statements(user_id: UUID, email: str) -> list[Delete]:
    """Every row linked to the user, children first.

    Several tables use ``ON DELETE SET NULL``, which would leave personal data behind without an
    owner, so each table is deleted explicitly. ``test_account_deletion.py`` fails when a table that
    references users is missing here.
    """

    application_ids = select(Application.id).where(Application.user_id == user_id)
    sop_ids = select(SOPDocument.id).where(SOPDocument.user_id == user_id)
    upload_ids = select(DocumentUpload.id).where(DocumentUpload.user_id == user_id)

    return [
        delete(DocumentProcessingJob).where(
            or_(DocumentProcessingJob.user_id == user_id, DocumentProcessingJob.document_id.in_(upload_ids))
        ),
        delete(DocumentUpload).where(DocumentUpload.user_id == user_id),
        delete(SOPFeedback).where(or_(SOPFeedback.user_id == user_id, SOPFeedback.document_id.in_(sop_ids))),
        delete(SOPCollaborationSession).where(
            or_(SOPCollaborationSession.user_id == user_id, SOPCollaborationSession.document_id.in_(sop_ids))
        ),
        delete(SOPHistory).where(or_(SOPHistory.user_id == user_id, SOPHistory.document_id.in_(sop_ids))),
        delete(SOPComment).where(or_(SOPComment.user_id == user_id, SOPComment.document_id.in_(sop_ids))),
        delete(SOPVersion).where(SOPVersion.document_id.in_(sop_ids)),
        delete(SOPDocument).where(SOPDocument.user_id == user_id),
        delete(AIUsageEvent).where(AIUsageEvent.user_id == user_id),
        delete(PlannerNotification).where(PlannerNotification.user_id == user_id),
        delete(PlannerSchedule).where(PlannerSchedule.user_id == user_id),
        delete(PlannerTask).where(PlannerTask.user_id == user_id),
        delete(PlannerHistory).where(PlannerHistory.user_id == user_id),
        delete(TwinTimelineEntry).where(TwinTimelineEntry.user_id == user_id),
        delete(TwinEvent).where(TwinEvent.user_id == user_id),
        delete(StudentDigitalTwin).where(StudentDigitalTwin.user_id == user_id),
        delete(ApplicationActivity).where(
            or_(ApplicationActivity.user_id == user_id, ApplicationActivity.application_id.in_(application_ids))
        ),
        delete(ApplicationDeadline).where(ApplicationDeadline.application_id.in_(application_ids)),
        delete(ApplicationNote).where(ApplicationNote.application_id.in_(application_ids)),
        delete(ApplicationTask).where(ApplicationTask.application_id.in_(application_ids)),
        delete(ApplicationDocument).where(ApplicationDocument.application_id.in_(application_ids)),
        delete(Application).where(Application.user_id == user_id),
        delete(SavedScholarshipDeadline).where(SavedScholarshipDeadline.user_id == user_id),
        delete(RecommendationHistory).where(RecommendationHistory.user_id == user_id),
        delete(ScholarshipRecommendationHistory).where(ScholarshipRecommendationHistory.user_id == user_id),
        delete(ProfileAnalysis).where(ProfileAnalysis.user_id == user_id),
        delete(StudentProfile).where(StudentProfile.user_id == user_id),
        delete(ChatSession).where(ChatSession.user_id == user_id),
        delete(ProductFeedback).where(ProductFeedback.user_id == user_id),
        delete(PasswordResetToken).where(PasswordResetToken.user_id == user_id),
        # The waitlist has no user id; the email address is the only link.
        delete(WaitlistEntry).where(func.lower(WaitlistEntry.email) == normalize_email(email)),
        delete(User).where(User.id == user_id),
    ]


class AccountDeletionService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def delete_account(self, user: User, data: AccountDeletionRequest) -> None:
        user_id = user.id
        await self._check_rate_limit(user_id)
        if not verify_password(data.current_password, user.hashed_password):
            # Not 401: the session is still valid, and the web app treats 401 as signed out.
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=WRONG_PASSWORD_MESSAGE)

        try:
            chat_session_ids, file_urls = await self._delete_rows(user_id)
        except DBAPIError as exc:
            await self.db.rollback()
            if getattr(exc.orig, "sqlstate", None) in {_LOCK_NOT_AVAILABLE, _DEADLOCK_DETECTED}:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=ACCOUNT_BUSY_MESSAGE
                ) from exc
            raise

        # Files go after the row deletes succeed but before the commit. If storage fails, the rollback
        # keeps the account and its upload records, so the user can retry and no file loses its owner.
        try:
            await asyncio.to_thread(purge_user_files, user_id, file_urls)
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Account deletion stopped: file storage failed for user %s", user_id)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=FILES_NOT_REMOVED_MESSAGE
            ) from exc

        # get_db commits only after the response is sent, which is too late to report a failure.
        await self.db.commit()
        logger.info("Account deleted for user %s", user_id)
        await _clear_cached_data(user_id, chat_session_ids)

    async def _check_rate_limit(self, user_id: UUID) -> None:
        attempt = await get_rate_limiter().consume(
            f"account-delete:{user_id}",
            limit=settings.auth_account_delete_max_attempts,
            window_seconds=settings.auth_account_delete_rate_window_seconds,
        )
        if not attempt.allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many attempts to delete this account. Try again later.",
                headers={"Retry-After": str(attempt.retry_after_seconds)},
            )

    async def _delete_rows(self, user_id: UUID) -> tuple[list[UUID], list[str]]:
        await self.db.execute(text(f"SET LOCAL lock_timeout = '{_LOCK_TIMEOUT}'"))
        # Blocks new rows for this user (their foreign keys need this lock) until the deletion ends.
        email = await self.db.scalar(select(User.email).where(User.id == user_id).with_for_update())
        if email is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

        chat_session_ids = list(await self.db.scalars(select(ChatSession.id).where(ChatSession.user_id == user_id)))
        file_urls = await DocumentUploadRepository(self.db).list_file_urls_for_user(user_id)
        for statement in account_delete_statements(user_id, email):
            await self.db.execute(statement, execution_options={"synchronize_session": False})
        return chat_session_ids, file_urls


async def _clear_cached_data(user_id: UUID, chat_session_ids: list[UUID]) -> None:
    """Best effort: the account is already gone, and every key except the queue expires within a day."""

    if not settings.redis_enabled:
        return

    planner_cache = RecommendationCache(prefix=PlannerService.CACHE_PREFIX)
    keys = [
        f"{EventBus.PREFIX}{user_id}",
        *(f"{ConversationMemory.PREFIX}{session_id}" for session_id in chat_session_ids),
        *(planner_cache.build_cache_key({"user_id": str(user_id), "horizon": days}) for days in range(7, 91)),
    ]
    client = redis.from_url(
        settings.redis_url, encoding="utf-8", decode_responses=True, socket_connect_timeout=2, socket_timeout=5
    )
    try:
        await client.delete(*keys)
        for item in await client.lrange(QUEUE_KEY, 0, -1):
            if json.loads(item).get("user_id") == str(user_id):
                await client.lrem(QUEUE_KEY, 0, item)
    except Exception as exc:
        logger.warning("Could not clear cached data after deleting user %s: %s", user_id, exc)
    finally:
        await client.aclose()
