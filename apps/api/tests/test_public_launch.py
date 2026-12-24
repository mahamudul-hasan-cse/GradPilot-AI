"""Launch public endpoints: waitlist rules, analytics allowlist, catalog counts."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.core.rate_limit import enforce_rate_limit, reset_rate_limits_for_tests
from app.db.session import get_db
from app.main import app
from app.models.analytics_event import ALLOWED_PUBLIC_ANALYTICS_EVENTS
from app.services.public_catalog_stats import get_catalog_stats
from app.services.scholarship import ScholarshipService
from app.services.university import UniversityService
from app.services.waitlist import ALLOWED_WAITLIST_PLANS, WaitlistService
from app.schemas.public import WaitlistSignupRequest


def _sql(statement) -> str:
    return str(statement.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))


@pytest.mark.asyncio
async def test_catalog_stats_count_what_the_catalog_pages_list():
    db = AsyncMock()
    db.scalar = AsyncMock(side_effect=[36, 1])
    assert await get_catalog_stats(db) == {
        "universities": 36,
        "scholarships": 1,
        "open_scholarships": 1,
        "source": "database",
    }
    university_sql, scholarship_sql = (_sql(call.args[0]) for call in db.scalar.await_args_list)

    listing_db = AsyncMock()
    listing_db.scalar = AsyncMock(return_value=1)
    listing_db.execute = AsyncMock(return_value=MagicMock())
    await ScholarshipService(listing_db).search_scholarships()
    assert scholarship_sql == _sql(listing_db.scalar.await_args.args[0])
    assert "deadline_status" in scholarship_sql

    await UniversityService(listing_db).search_universities()
    assert university_sql == _sql(listing_db.execute.await_args.args[0])


@pytest.mark.asyncio
async def test_catalog_stats_empty_catalog_reports_zero():
    db = AsyncMock()
    db.scalar = AsyncMock(return_value=0)
    stats = await get_catalog_stats(db)
    assert (stats["universities"], stats["open_scholarships"]) == (0, 0)


@pytest.mark.asyncio
async def test_catalog_stats_unavailable_instead_of_guessing(client):
    db = AsyncMock()
    db.scalar = AsyncMock(side_effect=RuntimeError("no database"))
    app.dependency_overrides[get_db] = lambda: db
    try:
        response = await client.get("/api/v1/public/catalog-stats")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 503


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