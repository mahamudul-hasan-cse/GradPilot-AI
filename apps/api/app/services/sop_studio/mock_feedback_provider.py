"""Deterministic SOP feedback for local UI verification (DEBUG + SOP_FEEDBACK_DEV_MOCK only)."""

from __future__ import annotations

import json
import re


def _first_quote_passage(statement: str, min_words: int = 6, max_words: int = 12) -> str:
    words = re.findall(r"\S+", statement.strip())
    if len(words) < min_words:
        snippet = " ".join(words)
        return snippet if snippet else "my statement"
    return " ".join(words[:max_words])


class MockSOPFeedbackProvider:
    provider_name = "mock"
    model = "mock-sop-feedback"

    @property
    def is_available(self) -> bool:
        return True

    async def generate_text(self, prompt: str, **kwargs) -> str:
        # prompt includes fenced statement blocks; extract a short passage for a valid quote
        statement = prompt
        for marker in ("statement_", "STATEMENT_"):
            start = prompt.find(f"<{marker}")
            if start >= 0:
                inner = prompt[start:]
                end_tag = inner.find("\n")
                if end_tag >= 0:
                    body_start = end_tag + 1
                    close = inner.find("\n</", body_start)
                    if close >= 0:
                        statement = inner[body_start:close]
                        break

        quote = _first_quote_passage(statement)
        payload = {
            "points": [
                {
                    "category": "clarity",
                    "priority": "medium",
                    "quote": quote,
                    "issue": "This passage is broad; a reader cannot picture what you actually did.",
                    "suggestion": "Name one project, timeframe, or outcome tied to this sentence.",
                }
            ]
        }
        return json.dumps(payload)