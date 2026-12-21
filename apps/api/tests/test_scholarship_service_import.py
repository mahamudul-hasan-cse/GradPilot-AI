"""Ensure scholarship service loads (combined-stack merge must keep model import)."""


def test_scholarship_service_imports_cleanly():
    from app.services.scholarship import ScholarshipService

    assert ScholarshipService is not None