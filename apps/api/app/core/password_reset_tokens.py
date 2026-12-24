"""Hashing helpers for single-use password reset tokens."""

from __future__ import annotations

import hashlib
import secrets

from app.core.config import settings


def generate_reset_token() -> str:
    return secrets.token_urlsafe(32)


def hash_reset_token(plain_token: str) -> str:
    material = f"{settings.effective_jwt_secret}:{plain_token}".encode()
    return hashlib.sha256(material).hexdigest()