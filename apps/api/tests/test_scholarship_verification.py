from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.schemas.scholarship import ScholarshipResponse
from app.services.scholarship_verification import (
    ScholarshipRecord,
    compute_is_expired,
    compute_is_stale,
    scholarship_sort_key,
    scholarship_status,
    scholarship_status_label,
)

CHECKED = datetime(2026, 12, 24, tzinfo=timezone.utc)


def _row(**kwargs):
    defaults = {
        "title": "Test award",
        "deadline_status": "open",
        "deadline": None,
        "opens_on": None,
        "opens_text": None,
        "dates_vary_by": None,
        "status_until": None,
        "last_checked_at": CHECKED,
    }
    return SimpleNamespace(**{**defaults, **kwargs})


def _view(row, *when):
    day = date(*when)
    return scholarship_status(row, reference=day), scholarship_status_label(row, reference=day)


def test_round_opens_and_closes_by_date_alone():
    row = _row(deadline_status="upcoming", opens_on=date(2027, 2, 8), deadline=date(2027, 2, 24))
    assert _view(row, 2027, 2, 7) == ("upcoming", "Opens 8 Feb 2027")
    assert _view(row, 2027, 2, 8) == ("open", "Open · closes 24 Feb 2027")
    assert _view(row, 2027, 2, 24) == ("open", "Open · closes 24 Feb 2027")
    assert _view(row, 2027, 2, 25) == ("not_announced", "Dates not announced")


def test_varying_deadlines_never_show_a_date():
    row = _row(dates_vary_by="university", status_until=date(2027, 5, 28))
    assert _view(row, 2027, 1, 1) == ("open", "Open · deadlines vary by university")
    assert _view(row, 2027, 5, 29) == ("not_announced", "Dates not announced")


def test_month_level_opening_keeps_the_published_wording():
    row = _row(
        deadline_status="upcoming",
        opens_on=date(2027, 4, 30),
        opens_text="April 2027",
        status_until=date(2027, 8, 31),
    )
    assert _view(row, 2027, 4, 30) == ("open", "Open · closing date not published")
    assert _view(row, 2027, 4, 29) == ("upcoming", "Opens April 2027")


def test_upcoming_without_an_opening_date_does_not_open_by_itself():
    row = _row(deadline_status="upcoming", opens_text="early 2027", status_until=date(2027, 3, 31))
    assert _view(row, 2027, 3, 31) == ("upcoming", "Opens early 2027")
    assert _view(row, 2027, 4, 1)[0] == "not_announced"


def test_open_without_any_closing_date_expires_with_the_check():
    row = _row(dates_vary_by="university")
    assert _view(row, 2027, 3, 24)[0] == "open"
    assert _view(row, 2027, 3, 25)[0] == "not_announced"


def test_unreviewed_seed_rows_with_old_dates_stay_closed():
    row = _row(deadline_status=None, deadline=date(2025, 4, 30), last_checked_at=None)
    assert _view(row, 2026, 12, 24)[0] == "closed"


def test_sort_puts_open_first_then_upcoming_then_not_announced():
    rows = [
        _row(title="none", deadline_status="unannounced"),
        _row(title="later", deadline=date(2027, 4, 1)),
        _row(title="opens", deadline_status="upcoming", opens_on=date(2027, 1, 15)),
        _row(title="varies", dates_vary_by="course", status_until=date(2027, 1, 6)),
        _row(title="sooner", deadline=date(2027, 1, 10)),
    ]
    ordered = sorted(rows, key=lambda r: scholarship_sort_key(r, reference=date(2026, 12, 24)))
    assert [r.title for r in ordered] == ["varies", "sooner", "later", "opens", "none"]


@pytest.mark.parametrize(
    "bad",
    [
        {"deadline_status": "unannounced", "deadline": date(2027, 1, 1)},
        {"deadline_status": "unannounced", "opens_on": date(2027, 1, 1)},
        {"deadline_status": "open", "deadline": date(2027, 1, 1), "dates_vary_by": "course"},
        {"deadline_status": "open", "deadline": date(2027, 1, 1), "opens_on": date(2027, 2, 1)},
        {"deadline_status": "open", "source_url": "not a url"},
        {"deadline_status": "open", "unknown_field": 1},
    ],
)
def test_record_rejects_misleading_data(bad):
    base = {
        "external_id": "test-row",
        "title": "Test",
        "provider": "Test",
        "currency": "USD",
        "source_url": "https://example.com/",
        "last_checked_at": CHECKED,
    }
    ScholarshipRecord(**base, deadline_status="open")
    with pytest.raises(ValueError):
        ScholarshipRecord(**{**base, **bad})


def test_compute_is_expired_respects_status():
    ref = date(2026, 12, 22)
    assert compute_is_expired(deadline=date(2027, 1, 1), deadline_status="open", reference=ref) is False
    assert compute_is_expired(deadline=date(2026, 1, 1), deadline_status="open", reference=ref) is True
    assert compute_is_expired(deadline=None, deadline_status="unannounced", reference=ref) is False
    assert compute_is_expired(deadline=date(2027, 1, 1), deadline_status="closed", reference=ref) is True


def test_compute_is_stale():
    ref = datetime(2026, 12, 22, tzinfo=timezone.utc)
    assert compute_is_stale(None, reference=ref) is True
    fresh = datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert compute_is_stale(fresh, reference=ref, stale_days=90) is False
    old = datetime(2026, 8, 1, tzinfo=timezone.utc)
    assert compute_is_stale(old, reference=ref, stale_days=90) is True


def test_scholarship_response_computed_fields():
    model = ScholarshipResponse.model_validate(
        {
            "id": uuid4(),
            "title": "Demo",
            "provider": "Demo",
            "country": "Finland",
            "amount": Decimal("1000"),
            "currency": "EUR",
            "description": None,
            "eligibility": None,
            "deadline": date(2099, 1, 5),
            "application_url": "https://example.com/apply",
            "source_url": "https://example.com/source",
            "last_checked_at": datetime(2020, 8, 1, tzinfo=timezone.utc),
            "deadline_status": "open",
            "status_until": date(2099, 1, 5),
            "is_active": True,
            "created_at": CHECKED,
        }
    )
    body = model.model_dump(mode="json")
    assert body["status"] == "open"
    assert body["status_label"] == "Open · closes 5 Jan 2099"
    assert body["is_expired"] is False
    assert body["is_stale"] is True
    assert "status_until" not in body
