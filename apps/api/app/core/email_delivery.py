"""Transactional email delivery for deadline reminders."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx

from app.core.config import present_secret, settings

logger = logging.getLogger(__name__)


class EmailNotConfiguredError(RuntimeError):
    """Raised when a send was requested but no email provider is configured."""


@dataclass(frozen=True)
class DeadlineReminderEmail:
    to_email: str
    student_name: str
    deadline_title: str
    due_date_iso: str
    days_remaining: int
    unsubscribe_url: str


def email_provider_configured() -> bool:
    provider = (settings.email_provider or "").strip().lower()
    if provider in {"", "none", "disabled"}:
        return False
    if provider == "resend":
        return present_secret(settings.resend_api_key) is not None and bool(
            (settings.email_from_address or "").strip()
        )
    return False


def require_email_provider() -> None:
    if not email_provider_configured():
        raise EmailNotConfiguredError(
            "Email provider is not configured. Set EMAIL_PROVIDER, EMAIL_FROM_ADDRESS, "
            "and the provider API key (e.g. RESEND_API_KEY) before processing reminders."
        )


async def send_deadline_reminder_email(payload: DeadlineReminderEmail) -> None:
    """Send one reminder email. Raises EmailNotConfiguredError if provider is missing."""

    require_email_provider()
    provider = (settings.email_provider or "").strip().lower()
    if provider == "resend":
        await _send_via_resend(payload)
        return
    raise EmailNotConfiguredError(f"Unsupported EMAIL_PROVIDER value: {settings.email_provider!r}")


async def _send_via_resend(payload: DeadlineReminderEmail) -> None:
    api_key = present_secret(settings.resend_api_key)
    from_addr = (settings.email_from_address or "").strip()
    assert api_key and from_addr  # guarded by email_provider_configured

    subject = f"GradPilot: {payload.deadline_title} in {payload.days_remaining} day"
    if payload.days_remaining != 1:
        subject += "s"
    body_text = (
        f"Hi {payload.student_name},\n\n"
        f'Your "{payload.deadline_title}" is due on {payload.due_date_iso} '
        f"({payload.days_remaining} day{'s' if payload.days_remaining != 1 else ''} from today).\n\n"
        "Open GradPilot to review your application workspace and checklist.\n\n"
        f"Unsubscribe from deadline emails: {payload.unsubscribe_url}\n"
    )
    body_html = (
        f"<p>Hi {payload.student_name},</p>"
        f"<p>Your <strong>{payload.deadline_title}</strong> is due on "
        f"<strong>{payload.due_date_iso}</strong> "
        f"({payload.days_remaining} day{'s' if payload.days_remaining != 1 else ''} from today).</p>"
        f'<p><a href="{payload.unsubscribe_url}">Unsubscribe</a> from deadline reminder emails.</p>'
    )

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "from": from_addr,
                "to": [payload.to_email],
                "subject": subject,
                "text": body_text,
                "html": body_html,
            },
        )
        if response.status_code >= 400:
            logger.error("Resend API error status=%s body=%s", response.status_code, response.text[:500])
            response.raise_for_status()