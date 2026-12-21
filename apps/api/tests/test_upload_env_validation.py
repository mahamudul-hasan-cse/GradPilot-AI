"""Production upload storage configuration."""

import pytest

from app.core.config import Settings
from app.core import env_validation


def test_production_blob_requires_connection_string(monkeypatch):
    prod = Settings(
        ENVIRONMENT="production",
        DEBUG=False,
        UPLOAD_BACKEND="blob",
        JWT_SECRET="secure-jwt-secret-with-enough-characters-here",
        OPENROUTER_API_KEY="test-openrouter-key",
        AZURE_STORAGE_CONNECTION_STRING=None,
    )
    monkeypatch.setattr(env_validation, "settings", prod)
    with pytest.raises(RuntimeError, match="AZURE_STORAGE_CONNECTION_STRING"):
        env_validation.validate_environment()