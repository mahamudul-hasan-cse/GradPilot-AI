from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from app.data.verified_scholarships import VERIFIED_SCHOLARSHIPS
from app.schemas.scholarship import ScholarshipResponse
from app.services.scholarship_verification import (
    compute_is_expired,
    compute_is_stale,
    validate_import_records,
)


def test_verified_dataset_validates():
    records = validate_import_records(VERIFIED_SCHOLARSHIPS)
    assert len(records) >= 25
    external_ids = {r.external_id for r in records}
    assert len(external_ids) == len(records)


def test_unannounced_must_not_have_deadline():
    bad = {
        "external_id": "test-bad",
        "title": "Test",
        "provider": "Test",
        "source_url": "https://example.com/",
        "last_checked_at": datetime(2026, 12, 22, tzinfo=timezone.utc),
        "deadline_status": "unannounced",
        "deadline": date(2027, 1, 1),
    }
    with pytest.raises(ValueError):
        validate_import_records([bad])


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
    payload = {
        "id": uuid4(),
        "title": "Demo",
        "provider": "Demo",
        "country": "Finland",
        "amount": Decimal("1000"),
        "currency": "EUR",
        "description": None,
        "eligibility": None,
        "deadline": date(2027, 1, 5),
        "application_url": "https://example.com/apply",
        "source_url": "https://example.com/source",
        "last_checked_at": datetime(2026, 8, 1, tzinfo=timezone.utc),
        "deadline_status": "open",
        "degree_level": "masters",
        "funding_type": "full",
        "minimum_gpa": None,
        "minimum_ielts": Decimal("6.5"),
        "research_required": False,
        "work_experience_required_years": None,
        "eligible_nationalities": ["BD"],
        "eligible_majors": ["Computer Science"],
        "is_active": True,
        "created_at": datetime(2026, 12, 22, tzinfo=timezone.utc),
    }
    model = ScholarshipResponse.model_validate(payload)
    assert model.is_expired is False
    assert model.is_stale is True