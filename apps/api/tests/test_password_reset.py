"""Forgot-password flow: enumeration safety, tokens, and rate limits."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.core.config import settings
from app.core.password_reset_tokens import generate_reset_token, hash_reset_token
from app.core.rate_limit import get_rate_limiter
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.schemas.auth import PasswordResetComplete, PasswordResetRequest
from app.services.password_reset import (
    INVALID_RESET_TOKEN_MESSAGE,
    PASSWORD_RESET_GENERIC_MESSAGE,
    PASSWORD_RESET_UNAVAILABLE_MESSAGE,
    PasswordResetService,
)


def _user() -> User:
    return User(
        id=uuid4(),
        email="student@example.com",
        hashed_password="hashed",
        full_name="Student",
        is_active=True,
    )


@pytest.fixture
def reset_service() -> PasswordResetService:
    db = AsyncMock()
    service = PasswordResetService(db)
    service.user_repo = AsyncMock()
    service.token_repo = AsyncMock()
    return service


class TestPasswordResetRequest:
    @pytest.mark.asyncio
    async def test_unknown_email_same_response_as_known(self, reset_service: PasswordResetService, monkeypatch):
        monkeypatch.setattr(settings, "email_provider", "resend")
        monkeypatch.setattr(settings, "resend_api_key", "key")
        monkeypatch.setattr(settings, "email_from_address", "GradPilot <noreply@example.com>")
        monkeypatch.setattr(settings, "redis_enabled", False)
        await get_rate_limiter().reset("password-reset:student@example.com:unknown")

        reset_service.user_repo.get_by_email = AsyncMock(return_value=None)
        with patch("app.services.password_reset.send_password_reset_email", new_callable=AsyncMock) as send_mock:
            response = await reset_service.request_reset(
                PasswordResetRequest(email="student@example.com"),
                client_host=None,
            )
        assert response.message == PASSWORD_RESET_GENERIC_MESSAGE
        assert response.email_delivery_available is True
        send_mock.assert_not_called()

    @pytest.mark.asyncio
    async def test_known_email_sends_reset(self, reset_service: PasswordResetService, monkeypatch):
        monkeypatch.setattr(settings, "email_provider", "resend")
        monkeypatch.setattr(settings, "resend_api_key", "key")
        monkeypatch.setattr(settings, "email_from_address", "GradPilot <noreply@example.com>")
        monkeypatch.setattr(settings, "redis_enabled", False)
        await get_rate_limiter().reset("password-reset:student@example.com:unknown")

        user = _user()
        reset_service.user_repo.get_by_email = AsyncMock(return_value=user)
        reset_service.token_repo.delete_unused_for_user = AsyncMock()
        reset_service.token_repo.create = AsyncMock()

        with patch("app.services.password_reset.send_password_reset_email", new_callable=AsyncMock) as send_mock:
            response = await reset_service.request_reset(
                PasswordResetRequest(email=user.email),
                client_host=None,
            )

        assert response.message == PASSWORD_RESET_GENERIC_MESSAGE
        send_mock.assert_awaited_once()
        reset_service.token_repo.create.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_email_not_configured_safe_response(self, reset_service: PasswordResetService, monkeypatch):
        monkeypatch.setattr(settings, "email_provider", "none")
        monkeypatch.setattr(settings, "redis_enabled", False)
        await get_rate_limiter().reset("password-reset:nobody@example.com:unknown")

        reset_service.user_repo.get_by_email = AsyncMock(return_value=_user())
        with patch("app.services.password_reset.send_password_reset_email", new_callable=AsyncMock) as send_mock:
            response = await reset_service.request_reset(
                PasswordResetRequest(email="nobody@example.com"),
                client_host=None,
            )

        assert response.email_delivery_available is False
        assert response.message == PASSWORD_RESET_UNAVAILABLE_MESSAGE
        reset_service.user_repo.get_by_email.assert_not_called()
        send_mock.assert_not_called()

    @pytest.mark.asyncio
    async def test_rate_limited(self, reset_service: PasswordResetService, monkeypatch):
        monkeypatch.setattr(settings, "email_provider", "resend")
        monkeypatch.setattr(settings, "resend_api_key", "key")
        monkeypatch.setattr(settings, "email_from_address", "GradPilot <noreply@example.com>")
        monkeypatch.setattr(settings, "auth_password_reset_max_attempts", 2)
        monkeypatch.setattr(settings, "redis_enabled", False)

        reset_service.user_repo.get_by_email = AsyncMock(return_value=None)
        with patch("app.services.password_reset.send_password_reset_email", new_callable=AsyncMock):
            await reset_service.request_reset(PasswordResetRequest(email="a@example.com"), client_host="1.2.3.4")
            await reset_service.request_reset(PasswordResetRequest(email="a@example.com"), client_host="1.2.3.4")
            with pytest.raises(HTTPException) as exc:
                await reset_service.request_reset(
                    PasswordResetRequest(email="a@example.com"),
                    client_host="1.2.3.4",
                )
        assert exc.value.status_code == 429


class TestPasswordResetComplete:
    @pytest.mark.asyncio
    async def test_reset_success(self, reset_service: PasswordResetService):
        user = _user()
        plain = generate_reset_token()
        record = PasswordResetToken(
            id=uuid4(),
            user_id=user.id,
            token_hash=hash_reset_token(plain),
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        )
        reset_service.token_repo.get_valid_by_plain_token = AsyncMock(return_value=record)
        reset_service.user_repo.get_by_id = AsyncMock(return_value=user)
        reset_service.user_repo.update = AsyncMock()
        reset_service.token_repo.update = AsyncMock()
        reset_service.token_repo.delete_unused_for_user = AsyncMock()

        await reset_service.complete_reset(
            PasswordResetComplete(token=plain, password="newpass-word"),
        )

        assert user.hashed_password != "hashed"
        assert record.used_at is not None
        reset_service.user_repo.update.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_expired_or_invalid_token_rejected(self, reset_service: PasswordResetService):
        reset_service.token_repo.get_valid_by_plain_token = AsyncMock(return_value=None)
        with pytest.raises(HTTPException) as exc:
            await reset_service.complete_reset(
                PasswordResetComplete(token="invalid-token", password="newpass-word"),
            )
        assert exc.value.status_code == 400
        assert exc.value.detail == INVALID_RESET_TOKEN_MESSAGE

    @pytest.mark.asyncio
    async def test_reuse_rejected(self, reset_service: PasswordResetService):
        reset_service.token_repo.get_valid_by_plain_token = AsyncMock(return_value=None)
        plain = generate_reset_token()
        with pytest.raises(HTTPException):
            await reset_service.complete_reset(
                PasswordResetComplete(token=plain, password="newpass-word"),
            )


class TestPasswordResetHttp:
    @pytest.mark.asyncio
    async def test_status_endpoint(self, client, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(settings, "email_provider", "none")
        response = await client.get("/api/v1/auth/password-reset/status")
        assert response.status_code == 200
        assert response.json()["email_delivery_available"] is False