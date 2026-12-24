"""Launch public endpoints: waitlist rules, analytics allowlist, catalog fallback."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.core.rate_limit import enforce_rate_limit, reset_rate_limits_for_tests
from app.models.analytics_event import ALLOWED_PUBLIC_ANALYTICS_EVENTS
from app.services.public_catalog_stats import SEED_SCHOLARSHIP_COUNT, SEED_UNIVERSITY_COUNT, get_catalog_stats
from app.services.waitlist import ALLOWED_WAITLIST_PLANS, WaitlistService
from app.schemas.public import WaitlistSignupRequest


@pytest.mark.asyncio
async def test_catalog_stats_seed_fallback_on_db_error():
    db = AsyncMock()
    db.scalar = AsyncMock(side_effect=RuntimeError("no database"))
    stats = await get_catalog_stats(db)
    assert stats["universities"] == SEED_UNIVERSITY_COUNT
    assert stats["scholarships"] == SEED_SCHOLARSHIP_COUNT
    assert stats["source"] == "seed"


def test_waitlist_plan_allowlist():
    assert "programme_eligibility_check" in ALLOWED_WAITLIST_PLANS


@pytest.mark.asyncio
async def test_waitlist_requires_consent():
    service = WaitlistService(AsyncMock())
    with pytest.raises(HTTPException) as exc:
        await service.signup(
            WaitlistSignupRequest(email="a@example.com", plan_id="programme_eligibility_check", consent=False)
        )
    assert exc.value.status_code == 422


@pytest.mark.asyncio
async def test_waitlist_unknown_plan_rejected():
    service = WaitlistService(AsyncMock())
    with pytest.raises(HTTPException) as exc:
        await service.signup(WaitlistSignupRequest(email="a@example.com", plan_id="unknown", consent=True))
    assert exc.value.status_code == 422


def test_analytics_event_allowlist_includes_key_steps():
    for event in ("page_view", "waitlist_submit", "register_complete", "feedback_submit"):
        assert event in ALLOWED_PUBLIC_ANALYTICS_EVENTS


def test_rate_limit_blocks_burst():
    reset_rate_limits_for_tests()
    request = MagicMock()
    request.headers = {}
    request.client = MagicMock(host="203.0.113.1")

    for _ in range(3):
        enforce_rate_limit(request, prefix="test", max_requests=3, window_seconds=60)
    with pytest.raises(HTTPException) as exc:
        enforce_rate_limit(request, prefix="test", max_requests=3, window_seconds=60)
    assert exc.value.status_code == 429
    reset_rate_limits_for_tests()