from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

ALLOWED_PUBLIC_ANALYTICS_EVENTS = frozenset({
    "page_view",
    "waitlist_open",
    "waitlist_submit",
    "waitlist_success",
    "register_start",
    "register_complete",
    "login",
    "feedback_submit",
    "pricing_view",
    "home_cta_click",
})


class AnalyticsEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "analytics_events"

    event_name: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    page_path: Mapped[str | None] = mapped_column(String(512))
    visitor_key: Mapped[str | None] = mapped_column(String(64))