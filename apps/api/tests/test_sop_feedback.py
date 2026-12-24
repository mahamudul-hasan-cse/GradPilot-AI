"""SOP feedback engine, limits, and safety checks."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.services.ai.safety import is_degraded_ai_response
from app.services.sop_studio.feedback_engine import (
    SOPFeedbackEngine,
    SOPFeedbackInput,
    find_passage,
    parse_feedback,
    predicts_admission,
)
from app.services.sop_studio.export_engine import SOPExportEngine
from app.services.sop_studio.feedback_service import _limit_message


SYNTHETIC_FLAWS = [
    {
        "name": "generic_cliche",
        "statement": " ".join(
            [
                "Since childhood I have been passionate about computer science and dream of attending a prestigious university.",
                "I want to study at Example University because it is world-class and cutting-edge.",
                "My career goal is to make an impact. In conclusion, I hope you will admit me.",
            ]
            * 8
        ),
        "expect_categories": {"cliches", "structure"},
    },
    {
        "name": "missing_evidence",
        "statement": " ".join(
            [
                "I am an excellent programmer and have led many successful projects that changed outcomes dramatically.",
                "I want to join the MSc programme to learn more and contribute to research.",
            ]
            * 10
        ),
        "expect_categories": {"evidence", "programme_fit"},
    },
]


MOCK_POINTS_JSON = {
    "points": [
        {
            "category": "cliches",
            "priority": "high",
            "quote": "Since childhood I have been passionate about computer science",
            "issue": "The opening relies on a stock phrase.",
            "suggestion": "Replace it with a specific moment that sparked your interest.",
        }
    ]
}


class _MockService:
    provider_name = "mock"
    model = "mock-model"
    is_available = True

    async def generate_text(self, *args, **kwargs) -> str:
        return json.dumps(MOCK_POINTS_JSON)


class TestSafety:
    def test_detects_fallback_banner(self):
        text = "Add OPENROUTER_API_KEY or GEMINI_API_KEY for a fuller AI-generated response."
        assert is_degraded_ai_response(text)

    def test_predicts_admission_phrases(self):
        assert predicts_admission("This will increase your chances of admission.")
        assert not predicts_admission("Add a concrete example from your internship.")


class TestFeedbackEngine:
    def test_quote_must_exist_in_statement(self):
        statement = " ".join(["I built a caching layer that cut latency by forty percent."] * 8)
        passage = find_passage(statement, "caching layer that cut latency")
        assert passage is not None

    def test_parse_drops_admission_prediction(self):
        statement = " ".join(["I enjoy distributed systems and want to study at Example U."] * 10)
        raw = json.dumps(
            {
                "points": [
                    {
                        "category": "programme_fit",
                        "priority": "high",
                        "quote": "want to study at Example",
                        "issue": "You will likely be admitted if you expand this.",
                        "suggestion": "Name a course from the syllabus.",
                    }
                ]
            }
        )
        points, dropped = parse_feedback(
            raw,
            SOPFeedbackInput(statement=statement, university_name="Example U", program_name="MSc CS"),
        )
        assert dropped == 1
        assert points == []

    @pytest.mark.asyncio
    async def test_engine_uses_mock_provider(self):
        engine = SOPFeedbackEngine(service=_MockService())
        statement = " ".join(["Since childhood I have been passionate about computer science research."] * 8)
        result = await engine.review(
            SOPFeedbackInput(statement=statement, university_name="Example", program_name="MSc")
        )
        assert result.points
        assert result.points[0].category == "cliches"

    @pytest.mark.parametrize("case", SYNTHETIC_FLAWS, ids=[case["name"] for case in SYNTHETIC_FLAWS])
    def test_synthetic_fixture_shape(self, case):
        assert len(case["statement"].split()) >= 50
        assert case["expect_categories"]


class TestFreeTierMessages:
    def test_daily_limit_message_is_friendly(self):
        usage = MagicMock()
        usage.monthly_limit = 15
        usage.daily_limit = 3
        usage.monthly_resets_at = datetime.now(UTC) + timedelta(days=10)
        usage.daily_resets_at = datetime.now(UTC) + timedelta(hours=4)
        msg = _limit_message(usage, "daily")
        assert "free" in msg.lower()
        assert "purchase" not in msg.lower() or "not available" in msg.lower()

    def test_monthly_limit_message(self):
        usage = MagicMock()
        usage.monthly_limit = 15
        usage.daily_limit = 3
        usage.monthly_resets_at = datetime.now(UTC) + timedelta(days=5)
        msg = _limit_message(usage, "monthly")
        assert "30-day" in msg


class TestExportUnicode:
    def test_pdf_handles_smart_quotes(self):
        engine = SOPExportEngine()
        data, _, _ = engine.export_pdf(title="Test", content_plain="She said “hello” to the committee.")
        assert data[:4] == b"%PDF"


@pytest.mark.asyncio
async def test_feedback_endpoint_requires_auth():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/sop-studio/feedback",
            json={
                "statement": " ".join(["word"] * 60),
                "university_name": "Example U",
                "program_name": "MSc",
            },
        )
    assert response.status_code == 401