"""Launch public endpoints: waitlist rules, analytics allowlist, catalog counts."""

from datetime import UTC, date, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.core.rate_limit import enforce_rate_limit, reset_rate_limits_for_tests
from app.db.session import get_db
from app.main import app
from app.models.analytics_event import ALLOWED_PUBLIC_ANALYTICS_EVENTS
from app.models.scholarship import Scholarship
from app.services.public_catalog_stats import get_catalog_stats
from app.services.scholarship import ScholarshipService
from app.services.university import UniversityService
from app.services.waitlist import ALLOWED_WAITLIST_PLANS, WaitlistService
from app.schemas.public import WaitlistSignupRequest


def _sql(statement) -> str:
    return str(statement.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))


def _scholarship(title: str, deadline_status: str | None, **values) -> Scholarship:
    return Scholarship(
        id=uuid4(),
        title=title,
        provider="Provider",
        currency="USD",
        deadline_status=deadline_status,
        last_checked_at=datetime.now(UTC),
        is_active=True,
        research_required=False,
        created_at=datetime.now(UTC),
        **values,
    )


def _db(universities: int, scholarships: list[Scholarship]) -> AsyncMock:
    db = AsyncMock()
    db.scalar = AsyncMock(return_value=universities)
    result = MagicMock()
    result.scalars.return_value.all.return_value = scholarships
    db.execute = AsyncMock(return_value=result)
    return db


@pytest.mark.asyncio
async def test_catalog_stats_count_what_the_catalog_pages_list():
    today = datetime.now(UTC).date()
    unchecked = _scholarship("Old seed row", None, deadline=date(2025, 4, 30))
    unchecked.last_checked_at = None
    db = _db(
        36,
        [
            _scholarship("Open", "open", deadline=today + timedelta(days=9)),
            _scholarship("Upcoming", "upcoming", opens_on=today + timedelta(days=9)),
            _scholarship("Ended", "open", deadline=today - timedelta(days=1)),
            _scholarship("Not announced", "unannounced"),
            unchecked,
        ],
    )
    assert await get_catalog_stats(db) == {
        "universities": 36,
        "scholarships": 4,
        "open_scholarships": 1,
        "source": "database",
    }
    university_sql = _sql(db.scalar.await_args.args[0])

    page = await ScholarshipService(db).search_scholarships()
    assert page.total == 4
    assert [item.status for item in page.items] == ["open", "upcoming", "not_announced", "not_announced"]

    listing_db = AsyncMock()
    listing_db.execute = AsyncMock(return_value=MagicMock())
    await UniversityService(listing_db).search_universities()
    assert university_sql == _sql(listing_db.execute.await_args.args[0])


@pytest.mark.asyncio
async def test_catalog_stats_empty_catalog_reports_zero():
    stats = await get_catalog_stats(_db(0, []))
    assert (stats["universities"], stats["scholarships"], stats["open_scholarships"]) == (0, 0, 0)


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