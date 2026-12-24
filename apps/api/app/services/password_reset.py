from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.email import normalize_email
from app.core.email_delivery import (
    EmailDeliveryError,
    PasswordResetEmail,
    email_delivery_limited,
    email_provider_configured,
    send_password_reset_email,
)
from app.core.password_reset_tokens import generate_reset_token, hash_reset_token
from app.core.rate_limit import get_rate_limiter
from app.core.security import get_password_hash
from app.db.session import AsyncSessionLocal
from app.models.password_reset_token import PasswordResetToken
from app.repositories.password_reset_token import PasswordResetTokenRepository
from app.repositories.user import UserRepository
from app.schemas.auth import (
    PasswordResetComplete,
    PasswordResetRequest,
    PasswordResetRequestResponse,
    PasswordResetStatusResponse,
)

logger = logging.getLogger(__name__)

PASSWORD_RESET_GENERIC_MESSAGE = (
    "If an account exists for this email, you will receive a password reset link shortly."
)
PASSWORD_RESET_LIMITED_MESSAGE = (
    "If an account exists for this email, we will try to send a password reset link. "
    "Emails may not reach students yet."
)
PASSWORD_RESET_UNAVAILABLE_MESSAGE = (
    "Password reset by email is not available on this deployment."
)
INVALID_RESET_TOKEN_MESSAGE = "Invalid or expired reset link."


class PasswordResetService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_repo = UserRepository(db)
        self.token_repo = PasswordResetTokenRepository(db)

    @staticmethod
    def status() -> PasswordResetStatusResponse:
        return PasswordResetStatusResponse(
            email_delivery_available=email_provider_configured(),
            email_delivery_limited=email_delivery_limited(),
        )

    async def request_reset(
        self,
        data: PasswordResetRequest,
        *,
        client_host: str | None = None,
    ) -> PasswordResetRequestResponse:
        """Build the response without looking up the account.

        The caller runs `deliver_password_reset` after responding, so neither the
        outcome nor the time taken depends on whether the account exists.
        """

        limiter = get_rate_limiter()
        normalized = normalize_email(data.email)
        rate_key = f"password-reset:{normalized}:{client_host or 'unknown'}"
        attempt = await limiter.consume(
            rate_key,
            limit=settings.auth_password_reset_max_attempts,
            window_seconds=settings.auth_password_reset_rate_window_seconds,
        )
        if not attempt.allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many password reset requests. Try again later.",
                headers={"Retry-After": str(attempt.retry_after_seconds)},
            )

        if not email_provider_configured():
            return PasswordResetRequestResponse(
                message=PASSWORD_RESET_UNAVAILABLE_MESSAGE,
                email_delivery_available=False,
            )

        limited = email_delivery_limited()
        return PasswordResetRequestResponse(
            message=PASSWORD_RESET_LIMITED_MESSAGE if limited else PASSWORD_RESET_GENERIC_MESSAGE,
            email_delivery_available=True,
            email_delivery_limited=limited,
        )

    async def send_reset_link(self, email: str) -> None:
        user = await self.user_repo.get_by_email(email)
        if user is None or not user.is_active:
            return

        plain_token = generate_reset_token()
        expires_at = datetime.now(UTC) + timedelta(minutes=settings.auth_password_reset_expire_minutes)
        await self.token_repo.delete_unused_for_user(user.id)
        await self.token_repo.create(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_reset_token(plain_token),
                expires_at=expires_at,
            )
        )
        await send_password_reset_email(
            PasswordResetEmail(
                to_email=user.email,
                student_name=user.full_name,
                reset_url=self._reset_url(plain_token),
                expires_minutes=settings.auth_password_reset_expire_minutes,
            )
        )

    async def complete_reset(self, data: PasswordResetComplete) -> None:
        record = await self.token_repo.get_valid_by_plain_token(data.token)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=INVALID_RESET_TOKEN_MESSAGE,
            )

        user = await self.user_repo.get_by_id(record.user_id)
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=INVALID_RESET_TOKEN_MESSAGE,
            )

        user.hashed_password = get_password_hash(data.password)
        record.used_at = datetime.now(UTC)
        await self.user_repo.update(user)
        await self.token_repo.update(record)
        await self.token_repo.delete_unused_for_user(user.id)

    def _reset_url(self, plain_token: str) -> str:
        web_base = (settings.web_app_url or "").rstrip("/")
        if web_base:
            return f"{web_base}/reset-password?token={plain_token}"
        base = (settings.app_public_url or "").rstrip("/")
        prefix = settings.api_v1_prefix.rstrip("/")
        if base:
            return f"{base}{prefix}/auth/password-reset/complete?token={plain_token}"
        return f"/reset-password?token={plain_token}"


async def deliver_password_reset(email: str) -> None:
    """Background task: create a reset token and email it, keeping the token only if the send succeeds."""

    try:
        async with AsyncSessionLocal() as session:
            await PasswordResetService(session).send_reset_link(email)
            await session.commit()
    except EmailDeliveryError:
        # Already logged with its status by the email layer.
        return
    except Exception as exc:
        # Database errors can include bound parameters such as the email, so log only the type.
        logger.error("Password reset delivery failed error=%s", type(exc).__name__)
