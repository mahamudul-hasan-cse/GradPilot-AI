"""Production upload storage configuration."""

import pytest

from app.core.config import Settings
from app.core.env_validation import validate_environment


def test_production_blob_requires_connection_string(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("UPLOAD_BACKEND", "blob")
    monkeypatch.setenv("AZURE_STORAGE_CONNECTION_STRING", "")
    monkeypatch.setenv("JWT_SECRET", "x" * 40)
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

  # pydantic settings cache
    from app.core import config as config_module

    config_module.get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="AZURE_STORAGE_CONNECTION_STRING"):
        validate_environment()
    config_module.get_settings.cache_clear()