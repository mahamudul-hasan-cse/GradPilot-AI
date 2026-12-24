from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.email import normalize_email
from app.core.email_delivery import (
    PasswordResetEmail,
    email_provider_configured,
    send_password_reset_email,
)
from app.core.password_reset_tokens import generate_reset_token, hash_reset_token
from app.core.rate_limit import get_rate_limiter
from app.core.security import get_password_hash
from app.models.password_reset_token import PasswordResetToken
from app.repositories.password_reset_token import PasswordResetTokenRepository
from app.repositories.user import UserRepository
from app.schemas.auth import (
    PasswordResetComplete,
    PasswordResetRequest,
    PasswordResetRequestResponse,
    PasswordResetStatusResponse,
)

PASSWORD_RESET_GENERIC_MESSAGE = (
    "If an account exists for this email, you will receive a password reset link shortly."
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
        return PasswordResetStatusResponse(email_delivery_available=email_provider_configured())

    async def request_reset(
        self,
        data: PasswordResetRequest,
        *,
        client_host: str | None = None,
    ) -> PasswordResetRequestResponse:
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

        delivery_available = email_provider_configured()
        if not delivery_available:
            # Same response for every email — no account enumeration.
            return PasswordResetRequestResponse(
                message=PASSWORD_RESET_UNAVAILABLE_MESSAGE,
                email_delivery_available=False,
            )

        user = await self.user_repo.get_by_email(data.email)
        if user is not None and user.is_active:
            plain_token = generate_reset_token()
            expires_at = datetime.now(UTC) + timedelta(minutes=settings.auth_password_reset_expire_minutes)
            await self.token_repo.delete_unused_for_user(user.id)
            entity = PasswordResetToken(
                user_id=user.id,
                token_hash=hash_reset_token(plain_token),
                expires_at=expires_at,
            )
            await self.token_repo.create(entity)
            reset_url = self._reset_url(plain_token)
            await send_password_reset_email(
                PasswordResetEmail(
                    to_email=user.email,
                    student_name=user.full_name,
                    reset_url=reset_url,
                    expires_minutes=settings.auth_password_reset_expire_minutes,
                )
            )

        return PasswordResetRequestResponse(
            message=PASSWORD_RESET_GENERIC_MESSAGE,
            email_delivery_available=True,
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