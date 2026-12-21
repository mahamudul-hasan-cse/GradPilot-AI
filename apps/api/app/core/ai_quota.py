"""Per-user AI usage quotas (free tier; billing hooks come later)."""

from __future__ import annotations

from fastapi import Depends, HTTPException, status

from app.core.config import settings
from app.core.dependencies import get_current_active_user
from app.core.rate_limit import get_rate_limiter
from app.models.user import User


def _paid_unlimited(user: User) -> bool:
    """Bypass quotas for operators; paid-plan detection will extend this later."""

    return user.role == "admin"


async def _enforce_daily_quota(
    user: User,
    *,
    scope: str,
    limit: int,
    product_label: str,
) -> None:
    if _paid_unlimited(user):
        return
    if limit <= 0:
        return

    limiter = get_rate_limiter()
    key = f"ai:{scope}:{user.id}"
    result = await limiter.consume(
        key,
        limit=limit,
        window_seconds=settings.ai_rate_limit_window_seconds,
    )
    if not result.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "message": (
                    f"You've reached your free plan limit of {limit} {product_label} per day. "
                    "Upgrade to Pro for unlimited access (billing coming soon)."
                ),
                "code": "ai_quota_exceeded",
                "scope": scope,
                "limit": limit,
                "retry_after_seconds": result.retry_after_seconds,
            },
            headers={"Retry-After": str(result.retry_after_seconds)},
        )


async def require_advisor_ai_quota(
    current_user: User = Depends(get_current_active_user),
) -> User:
    await _enforce_daily_quota(
        current_user,
        scope="advisor",
        limit=settings.ai_advisor_daily_limit,
        product_label="AI advisor messages",
    )
    return current_user


async def require_sop_ai_quota(
    current_user: User = Depends(get_current_active_user),
) -> User:
    await _enforce_daily_quota(
        current_user,
        scope="sop",
        limit=settings.ai_sop_daily_limit,
        product_label="SOP AI actions",
    )
    return current_user