"""SOP feedback: free-tier limits, provider errors, and owner-only storage."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.sop_studio import AIUsageEvent, SOPFeedback
from app.repositories.sop_studio import (
    AIUsageRepository,
    SOPDocumentRepository,
    SOPFeedbackRepository,
)
from app.schemas.sop_studio import (
    SOP_FEEDBACK_MAX_CHARS,
    SOP_FEEDBACK_MIN_WORDS,
    SOPFeedbackOverview,
    SOPFeedbackRequest,
    SOPFeedbackResponse,
    SOPFeedbackSummary,
    SOPFeedbackUsage,
)
from app.services.ai.errors import AIBusyError, AINotConfiguredError, AIServiceError, AITimeoutError
from app.services.sop_studio.feedback_engine import (
    InvalidFeedbackError,
    SOPFeedbackEngine,
    SOPFeedbackInput,
)
from app.services.sop_studio.utils import count_words

logger = logging.getLogger(__name__)

AI_USE_REMINDER = (
    "Before you use this feedback, read your target programme's rules on generative AI and declarations. "
    "Policies differ: some funders ban AI-written application essays, others require you to disclose AI use. "
    "Keep the statement in your own words."
)

_GEMINI_PRIVACY_NOTICE = (
    "Your statement is sent to Google Gemini for analysis. Google's terms warn against submitting personal "
    "or sensitive information on unpaid or free API tiers. Use a paid API key in production if students may "
    "include identifying details."
)

_FEATURE = "sop_feedback"
_DAILY = timedelta(hours=24)
_MONTHLY = timedelta(days=30)
_STARTED, _SUCCEEDED, _FAILED = "started", "succeeded", "failed"
_ATTEMPTS_PER_DAY = 3


class SOPFeedbackService:
    def __init__(self, db: AsyncSession, engine: SOPFeedbackEngine | None = None) -> None:
        self.db = db
        self.engine = engine or SOPFeedbackEngine()
        self.feedback_repo = SOPFeedbackRepository(db)
        self.document_repo = SOPDocumentRepository(db)
        self.usage_repo = AIUsageRepository(db)

    async def overview(self, user_id: UUID, *, skip: int = 0, limit: int = 20) -> SOPFeedbackOverview:
        reviews = await self.feedback_repo.list_for_user(user_id, skip=skip, limit=limit)
        provider, model = _provider_labels(self.engine)
        return SOPFeedbackOverview(
            ai_available=self.engine.is_available,
            ai_use_reminder=AI_USE_REMINDER,
            privacy_notice=_privacy_notice(provider),
            provider=provider,
            model=model,
            min_words=SOP_FEEDBACK_MIN_WORDS,
            max_chars=SOP_FEEDBACK_MAX_CHARS,
            usage=await self._usage(user_id),
            reviews=[SOPFeedbackSummary(**_summary_fields(review)) for review in reviews],
        )

    async def review(self, user_id: UUID, request: SOPFeedbackRequest) -> SOPFeedbackResponse:
        if request.document_id and not await self.document_repo.get_for_user(request.document_id, user_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SOP document not found")
        if not self.engine.is_available:
            raise _provider_http_error(AINotConfiguredError())

        event = await self._reserve(user_id)
        try:
            result = await self.engine.review(
                SOPFeedbackInput(
                    statement=request.statement,
                    university_name=request.university_name,
                    program_name=request.program_name,
                    program_details=request.program_details,
                )
            )
        except AIServiceError as exc:
            logger.warning("SOP feedback failed: %s (%s)", type(exc).__name__, exc)
            event.status = _FAILED
            await self.db.commit()
            raise _provider_http_error(exc) from exc

        event.status = _SUCCEEDED
        provider, _ = _provider_labels(self.engine)
        review = await self.feedback_repo.create(
            SOPFeedback(
                user_id=user_id,
                document_id=request.document_id,
                university_name=request.university_name,
                program_name=request.program_name,
                word_count=count_words(request.statement),
                points=[point.model_dump() for point in result.points],
                model=result.model,
                feedback_metadata={"provider": provider},
            )
        )
        return _to_response(review, provider=provider)

    async def get(self, user_id: UUID, feedback_id: UUID) -> SOPFeedbackResponse:
        review = await self._require(user_id, feedback_id)
        provider = (review.feedback_metadata or {}).get("provider")
        return _to_response(review, provider=provider)

    async def delete(self, user_id: UUID, feedback_id: UUID) -> None:
        await self.feedback_repo.delete(await self._require(user_id, feedback_id))

    async def _require(self, user_id: UUID, feedback_id: UUID) -> SOPFeedback:
        review = await self.feedback_repo.get_for_user(feedback_id, user_id)
        if review is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feedback not found")
        return review

    async def _reserve(self, user_id: UUID) -> AIUsageEvent:
        await self.usage_repo.lock_user(user_id)
        usage, block = await self._usage(user_id, include_block_reason=True)
        if usage.remaining <= 0:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=_limit_message(usage, block))
        event = await self.usage_repo.create(
            AIUsageEvent(user_id=user_id, feature=_FEATURE, status=_STARTED)
        )
        await self.db.commit()
        return event

    async def _usage(
        self, user_id: UUID, *, include_block_reason: bool = False
    ) -> SOPFeedbackUsage | tuple[SOPFeedbackUsage, str | None]:
        now = datetime.now(UTC)
        daily_limit = settings.sop_feedback_daily_limit
        monthly_limit = settings.sop_feedback_monthly_limit
        month_events = await self.usage_repo.list_since(user_id, _FEATURE, now - _MONTHLY)
        day_events = [event for event in month_events if _as_utc(event.created_at) > now - _DAILY]

        stale_before = now - timedelta(seconds=settings.sop_feedback_timeout_seconds * 2)

        def counted(events: list[AIUsageEvent]) -> list[AIUsageEvent]:
            return [
                event
                for event in events
                if event.status == _SUCCEEDED
                or (event.status == _STARTED and _as_utc(event.created_at) > stale_before)
            ]

        daily_counted = counted(day_events)
        monthly_counted = counted(month_events)
        daily_remaining = max(0, daily_limit - len(daily_counted))
        monthly_remaining = max(0, monthly_limit - len(monthly_counted))

        attempts_cap = daily_limit * _ATTEMPTS_PER_DAY
        if len(day_events) >= attempts_cap:
            daily_remaining = 0

        remaining = min(daily_remaining, monthly_remaining)
        usage = SOPFeedbackUsage(
            plan="free",
            daily_limit=daily_limit,
            daily_remaining=daily_remaining,
            daily_resets_at=_reset_at(daily_counted, _DAILY, now),
            monthly_limit=monthly_limit,
            monthly_remaining=monthly_remaining,
            monthly_resets_at=_reset_at(monthly_counted, _MONTHLY, now),
            remaining=remaining,
            limit=daily_limit,
        )
        if not include_block_reason:
            return usage
        block = None
        if remaining <= 0:
            if len(day_events) >= attempts_cap:
                block = "attempts"
            elif monthly_remaining <= 0:
                block = "monthly"
            else:
                block = "daily"
        return usage, block


def _reset_at(events: list[AIUsageEvent], window: timedelta, now: datetime) -> datetime | None:
    if not events:
        return None
    oldest = min(_as_utc(event.created_at) for event in events)
    return oldest + window


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _limit_message(usage: SOPFeedbackUsage, block: str | None) -> str:
    upgrade = " Extra reviews are not available for purchase yet."
    if block == "monthly":
        wait = usage.monthly_resets_at - datetime.now(UTC) if usage.monthly_resets_at else _MONTHLY
        days = max(1, round(wait.total_seconds() / 86400))
        return (
            f"You have used all {usage.monthly_limit} free SOP reviews for this 30-day period. "
            f"Your monthly allowance resets in about {days} day{'' if days == 1 else 's'}.{upgrade}"
        )
    if block == "attempts":
        return (
            "You have tried several times in a short window. Please wait an hour and try again. "
            "This does not use one of your completed reviews."
        )
    wait = usage.daily_resets_at - datetime.now(UTC) if usage.daily_resets_at else _DAILY
    hours = max(1, round(wait.total_seconds() / 3600))
    return (
        f"You have used all {usage.daily_limit} free SOP reviews for today. "
        f"Your daily allowance resets in about {hours} hour{'' if hours == 1 else 's'}.{upgrade}"
    )


def _provider_http_error(exc: AIServiceError) -> HTTPException:
    not_counted = "This attempt did not use one of your free reviews."
    if isinstance(exc, AINotConfiguredError):
        code, detail = status.HTTP_503_SERVICE_UNAVAILABLE, "SOP feedback is not available right now."
    elif isinstance(exc, AITimeoutError):
        code = status.HTTP_504_GATEWAY_TIMEOUT
        detail = f"The review took too long and was stopped. Try again. {not_counted}"
    elif isinstance(exc, AIBusyError):
        code = status.HTTP_503_SERVICE_UNAVAILABLE
        detail = f"The AI service is busy. Try again in a minute. {not_counted}"
    elif isinstance(exc, InvalidFeedbackError):
        code = status.HTTP_502_BAD_GATEWAY
        detail = f"The AI service did not return feedback we could check. Try again. {not_counted}"
    else:
        code = status.HTTP_503_SERVICE_UNAVAILABLE
        detail = f"The AI service could not be reached. Try again later. {not_counted}"
    return HTTPException(status_code=code, detail=detail)


def _provider_labels(engine: SOPFeedbackEngine) -> tuple[str | None, str | None]:
    if not engine.is_available:
        return None, None
    return engine.service.provider_name, engine.service.model


def _privacy_notice(provider: str | None) -> str | None:
    if provider == "gemini":
        return _GEMINI_PRIVACY_NOTICE
    return None


def _summary_fields(review: SOPFeedback) -> dict:
    return {
        "id": review.id,
        "document_id": review.document_id,
        "university_name": review.university_name,
        "program_name": review.program_name,
        "word_count": review.word_count,
        "point_count": len(review.points),
        "created_at": _as_utc(review.created_at),
    }


def _to_response(review: SOPFeedback, *, provider: str | None) -> SOPFeedbackResponse:
    return SOPFeedbackResponse(
        **_summary_fields(review),
        points=review.points,
        ai_use_reminder=AI_USE_REMINDER,
        provider=provider,
        model=review.model,
        privacy_notice=_privacy_notice(provider),
    )