from sqlalchemy import Boolean, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class WaitlistEntry(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "waitlist_entries"
    __table_args__ = (UniqueConstraint("email", "plan_id", name="uq_waitlist_email_plan"),)

    email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    plan_id: Mapped[str] = mapped_column(String(64), nullable=False)
    consent_given: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    consent_version: Mapped[str] = mapped_column(String(32), default="2025-12-22", nullable=False)
    source: Mapped[str | None] = mapped_column(String(64))