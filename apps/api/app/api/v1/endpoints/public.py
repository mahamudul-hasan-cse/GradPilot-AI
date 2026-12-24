import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.dependencies import get_current_active_user_optional
from app.core.rate_limit import enforce_rate_limit
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.public import (
    CatalogStatsResponse,
    ProductFeedbackRequest,
    PublicAnalyticsRequest,
    WaitlistSignupRequest,
    WaitlistSignupResponse,
)
from app.services.product_feedback import ProductFeedbackService
from app.services.public_analytics import PublicAnalyticsService
from app.services.public_catalog_stats import get_catalog_stats
from app.services.waitlist import WaitlistService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/public", tags=["Public"])


@router.get("/catalog-stats", response_model=CatalogStatsResponse)
async def catalog_stats(db: AsyncSession = Depends(get_db)) -> CatalogStatsResponse:
    try:
        stats = await get_catalog_stats(db)
    except Exception as exc:
        logger.error("Catalog stats unavailable error=%s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Catalog counts are temporarily unavailable.",
        ) from exc
    return CatalogStatsResponse(**stats)


@router.post("/waitlist", response_model=WaitlistSignupResponse, status_code=status.HTTP_201_CREATED)
async def join_waitlist(
    data: WaitlistSignupRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> WaitlistSignupResponse:
    enforce_rate_limit(request, prefix="waitlist", max_requests=10, window_seconds=3600)
    service = WaitlistService(db)
    return await service.signup(data)


@router.post("/analytics", response_model=MessageResponse, status_code=status.HTTP_202_ACCEPTED)
async def record_analytics(
    data: PublicAnalyticsRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    if not settings.public_analytics_enabled:
        return MessageResponse(message="Analytics disabled")
    enforce_rate_limit(request, prefix="analytics", max_requests=120, window_seconds=3600)
    service = PublicAnalyticsService(db)
    await service.record(data)
    return MessageResponse(message="Recorded")


@router.post("/feedback", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def submit_feedback(
    data: ProductFeedbackRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_current_active_user_optional),
) -> MessageResponse:
    if not settings.public_feedback_enabled:
        return MessageResponse(message="Feedback disabled")
    enforce_rate_limit(request, prefix="feedback", max_requests=20, window_seconds=3600)
    service = ProductFeedbackService(db)
    await service.submit(data, user_id=current_user.id if current_user else None)
    return MessageResponse(message="Thank you for your feedback")