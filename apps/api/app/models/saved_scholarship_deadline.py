from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import Boolean, Date, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class SavedScholarshipDeadline(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A scholarship deadline the student explicitly saved for email reminders."""

    __tablename__ = "saved_scholarship_deadlines"
    __table_args__ = (
        UniqueConstraint("user_id", "scholarship_id", name="uq_saved_scholarship_deadline_user_scholarship"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    scholarship_id: Mapped[UUID] = mapped_column(
        ForeignKey("scholarships.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    due_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reminder_offsets_sent: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="saved_scholarship_deadlines")