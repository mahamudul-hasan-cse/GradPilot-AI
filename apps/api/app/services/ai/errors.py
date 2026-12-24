"""Typed failures for generative AI callers."""

from __future__ import annotations


class AIServiceError(Exception):
    """The provider call failed and no usable text was returned."""


class GenerativeAIError(AIServiceError):
    """Raised when configured AI generation fails and fallback is disabled."""


class AINotConfiguredError(AIServiceError):
    """No provider API key is set."""


class AIBusyError(AIServiceError):
    """The provider is rate limiting requests."""


class AITimeoutError(AIServiceError):
    """The provider did not answer in time."""


def service_error_for_status(status_code: int | None) -> AIServiceError:
    if status_code == 429:
        return AIBusyError("provider rate limit")
    return AIServiceError(f"provider returned status {status_code}")