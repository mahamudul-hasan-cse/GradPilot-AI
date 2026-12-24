"""Email normalization for auth and lookups."""


def normalize_email(email: str) -> str:
    """Return a canonical form for storage and uniqueness checks."""

    return email.strip().casefold()