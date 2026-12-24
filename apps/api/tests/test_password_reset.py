"""Forgot-password flow: enumeration safety, tokens, and rate limits."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException

from app.core import email_delivery
from app.core.config import settings
from app.core.password_reset_tokens import generate_reset_token, hash_reset_token
from app.main import app
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.schemas.auth import PasswordResetComplete, PasswordResetRequest
from app.services import password_reset
from app.services.password_reset import (
    INVALID_RESET_TOKEN_MESSAGE,
    PASSWORD_RESET_GENERIC_MESSAGE,
    PASSWORD_RESET_LIMITED_MESSAGE,
    PASSWORD_RESET_UNAVAILABLE_MESSAGE,
    PasswordResetService,
    deliver_password_reset,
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


def _configure_resend(monkeypatch: pytest.MonkeyPatch, sender: str = "GradPilot <noreply@example.com>") -> None:
    monkeypatch.setattr(settings, "email_provider", "resend")
    monkeypatch.setattr(settings, "resend_api_key", "key")
    monkeypatch.setattr(settings, "email_from_address", sender)
    monkeypatch.setattr(settings, "redis_enabled", False)


@pytest.fixture
def background_db(monkeypatch: pytest.MonkeyPatch):
    """Replace the background task's session and repositories; `users` maps email to account."""

    session = AsyncMock()
    session.__aenter__.return_value = session
    session.__aexit__.return_value = False
    users: dict[str, User] = {}
    user_repo = AsyncMock()
    user_repo.get_by_email = AsyncMock(side_effect=lambda email: users.get(email))
    token_repo = AsyncMock()
    monkeypatch.setattr(password_reset, "AsyncSessionLocal", lambda: session)
    monkeypatch.setattr(password_reset, "UserRepository", lambda db: user_repo)
    monkeypatch.setattr(password_reset, "PasswordResetTokenRepository", lambda db: token_repo)
    return SimpleNamespace(session=session, users=users, user_repo=user_repo, token_repo=token_repo)


def _mock_resend(monkeypatch: pytest.MonkeyPatch, handler) -> list[httpx.Request]:
    requests: list[httpx.Request] = []
    real_client = httpx.AsyncClient

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return handler(request)

    monkeypatch.setattr(
        email_delivery,
        "httpx",
        SimpleNamespace(
            AsyncClient=lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs),
            HTTPError=httpx.HTTPError,
        ),
    )
    return requests


class TestPasswordResetRequest:
    @pytest.mark.asyncio
    async def test_response_is_built_without_account_lookup(self, reset_service: PasswordResetService, monkeypatch):
        _configure_resend(monkeypatch)
        response = await reset_service.request_reset(
            PasswordResetRequest(email=f"{uuid4()}@example.com"), client_host=None
        )
        assert response.message == PASSWORD_RESET_GENERIC_MESSAGE
        assert response.email_delivery_available is True
        assert response.email_delivery_limited is False
        reset_service.user_repo.get_by_email.assert_not_called()

    @pytest.mark.asyncio
    async def test_email_not_configured_safe_response(self, reset_service: PasswordResetService, monkeypatch):
        monkeypatch.setattr(settings, "email_provider", "none")
        monkeypatch.setattr(settings, "redis_enabled", False)
        response = await reset_service.request_reset(
            PasswordResetRequest(email=f"{uuid4()}@example.com"), client_host=None
        )
        assert response.email_delivery_available is False
        assert response.message == PASSWORD_RESET_UNAVAILABLE_MESSAGE
        reset_service.user_repo.get_by_email.assert_not_called()

    @pytest.mark.asyncio
    async def test_rate_limited(self, reset_service: PasswordResetService, monkeypatch):
        _configure_resend(monkeypatch)
        monkeypatch.setattr(settings, "auth_password_reset_max_attempts", 2)
        request = PasswordResetRequest(email=f"{uuid4()}@example.com")
        await reset_service.request_reset(request, client_host="1.2.3.4")
        await reset_service.request_reset(request, client_host="1.2.3.4")
        with pytest.raises(HTTPException) as exc:
            await reset_service.request_reset(request, client_host="1.2.3.4")
        assert exc.value.status_code == 429


class TestPasswordResetDelivery:
    @pytest.mark.asyncio
    async def test_known_email_sends_and_keeps_token(self, background_db, monkeypatch):
        _configure_resend(monkeypatch)
        sent = _mock_resend(monkeypatch, lambda request: httpx.Response(200, json={"id": "1"}))
        user = _user()
        background_db.users[user.email] = user

        await deliver_password_reset(user.email)

        assert len(sent) == 1
        background_db.token_repo.create.assert_awaited_once()
        background_db.session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    @pytest.mark.parametrize("active", [None, False])
    async def test_unknown_or_inactive_email_sends_nothing(self, background_db, monkeypatch, active):
        _configure_resend(monkeypatch)
        sent = _mock_resend(monkeypatch, lambda request: httpx.Response(200))
        user = _user()
        if active is not None:
            user.is_active = active
            background_db.users[user.email] = user

        await deliver_password_reset(user.email)

        assert sent == []
        background_db.token_repo.create.assert_not_called()

    @pytest.mark.asyncio
    async def test_rejection_logs_status_only_and_drops_token(self, background_db, monkeypatch, caplog):
        _configure_resend(monkeypatch)
        user = _user()
        background_db.users[user.email] = user
        sent = _mock_resend(
            monkeypatch,
            lambda request: httpx.Response(403, json={"message": "You can only send to owner@example.com"}),
        )

        with caplog.at_level(logging.INFO):
            await deliver_password_reset(user.email)

        background_db.session.commit.assert_not_called()
        app_logs = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("app."))
        assert "status=403" in app_logs
        token = json.loads(sent[0].content)["text"].split("token=")[1].split()[0]
        assert "@" not in caplog.text
        assert token not in caplog.text

    @pytest.mark.asyncio
    async def test_unexpected_error_is_swallowed_without_details(self, background_db, monkeypatch, caplog):
        _configure_resend(monkeypatch)
        background_db.user_repo.get_by_email.side_effect = RuntimeError("params: student@example.com")
        await deliver_password_reset("student@example.com")
        assert "error=RuntimeError" in caplog.text
        assert "@" not in caplog.text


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
        assert response.json()["email_delivery_limited"] is False

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("sender", "limited"),
        [
            ("onboarding@resend.dev", True),
            ("GradPilot <Onboarding@Resend.dev>", True),
            ("GradPilot <noreply@example.com>", False),
            ("resend.dev <noreply@notresend.dev>", False),
        ],
    )
    async def test_status_reports_test_sender(self, client, monkeypatch: pytest.MonkeyPatch, sender, limited):
        _configure_resend(monkeypatch, sender)
        body = (await client.get("/api/v1/auth/password-reset/status")).json()
        assert body == {"email_delivery_available": True, "email_delivery_limited": limited}

    @pytest.mark.asyncio
    @pytest.mark.parametrize("failure", ["rejected", "unreachable"])
    async def test_failed_send_looks_like_unknown_account(self, client, background_db, monkeypatch, failure):
        _configure_resend(monkeypatch, "onboarding@resend.dev")

        def fail(request: httpx.Request) -> httpx.Response:
            if failure == "unreachable":
                raise httpx.ConnectError("down", request=request)
            return httpx.Response(403)

        sent = _mock_resend(monkeypatch, fail)
        user = _user()
        user.email = f"{uuid4()}@example.com"
        background_db.users[user.email] = user

        url = "/api/v1/auth/password-reset/request"
        known = await client.post(url, json={"email": user.email})
        unknown = await client.post(url, json={"email": f"{uuid4()}@example.com"})

        assert len(sent) == 1
        assert known.status_code == unknown.status_code == 200
        assert known.content == unknown.content
        assert known.json()["message"] == PASSWORD_RESET_LIMITED_MESSAGE

    @pytest.mark.asyncio
    async def test_response_is_sent_before_account_lookup(self, background_db, monkeypatch):
        _configure_resend(monkeypatch)
        events: list[str] = []
        background_db.user_repo.get_by_email.side_effect = lambda email: events.append("lookup")
        body = json.dumps({"email": f"{uuid4()}@example.com"}).encode()

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        async def send(message):
            if message["type"] == "http.response.body" and not message.get("more_body"):
                events.append("responded")

        await app(
            {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": "POST",
                "scheme": "http",
                "path": "/api/v1/auth/password-reset/request",
                "raw_path": b"/api/v1/auth/password-reset/request",
                "query_string": b"",
                "root_path": "",
                "headers": [(b"content-type", b"application/json")],
                "client": ("127.0.0.1", 1),
                "server": ("test", 80),
            },
            receive,
            send,
        )
        assert events == ["responded", "lookup"]
