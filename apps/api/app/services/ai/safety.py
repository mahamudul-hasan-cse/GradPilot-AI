"""Helpers to avoid treating provider fallbacks as real model output."""

from __future__ import annotations

# Markers emitted only by ``fallback_response`` when no provider key is set or the call failed.
_FALLBACK_MARKERS = (
    "OPENROUTER_API_KEY or GEMINI_API_KEY",
    "Based on GradPilot's available knowledge:",
    "I don't have enough verified knowledge to answer that confidently yet.",
)


def is_degraded_ai_response(text: str) -> bool:
    """True when the string is our offline fallback, not a model completion."""
    normalized = (text or "").strip()
    if not normalized:
        return True
    return any(marker in normalized for marker in _FALLBACK_MARKERS)