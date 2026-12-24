"""Transactional email delivery for password resets and deadline reminders."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from email.utils import parseaddr

import httpx

from app.core.config import present_secret, settings

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"
# Resend's shared sender domain only delivers to the Resend account owner.
RESEND_TEST_DOMAIN = "resend.dev"


class EmailNotConfiguredError(RuntimeError):
    """Raised when a send was requested but no email provider is configured."""


class EmailDeliveryError(RuntimeError):
    """Raised when the provider did not accept a message. Never carries recipient or content."""


@dataclass(frozen=True)
class PasswordResetEmail:
    to_email: str
    student_name: str
    reset_url: str
    expires_minutes: int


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


def email_delivery_limited() -> bool:
    """True while the sender is Resend's test address, which cannot reach students."""

    if not email_provider_configured():
        return False
    _, address = parseaddr(settings.email_from_address or "")
    return address.rpartition("@")[2].strip().lower() == RESEND_TEST_DOMAIN


async def _post_to_resend(*, to_email: str, subject: str, text: str, html: str) -> None:
    api_key = present_secret(settings.resend_api_key)
    from_addr = (settings.email_from_address or "").strip()
    assert api_key and from_addr  # guarded by email_provider_configured

    # Provider error bodies can quote email addresses, so only the status is logged.
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                RESEND_API_URL,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": from_addr,
                    "to": [to_email],
                    "subject": subject,
                    "text": text,
                    "html": html,
                },
            )
    except httpx.HTTPError as exc:
        reason = type(exc).__name__
        logger.error("Resend request failed status=none error=%s", reason)
        raise EmailDeliveryError(f"Email provider unreachable ({reason})") from None

    if response.status_code >= 400:
        logger.error("Resend API error status=%s", response.status_code)
        raise EmailDeliveryError(f"Email provider returned status {response.status_code}")


def require_email_provider() -> None:
    if not email_provider_configured():
        raise EmailNotConfiguredError(
            "Email provider is not configured. Set EMAIL_PROVIDER, EMAIL_FROM_ADDRESS, "
            "and the provider API key (e.g. RESEND_API_KEY) before processing reminders."
        )


async def send_password_reset_email(payload: PasswordResetEmail) -> None:
    """Send a password reset link. Raises EmailNotConfiguredError if provider is missing."""

    require_email_provider()
    provider = (settings.email_provider or "").strip().lower()
    if provider == "resend":
        await _send_password_reset_via_resend(payload)
        return
    raise EmailNotConfiguredError(f"Unsupported EMAIL_PROVIDER value: {settings.email_provider!r}")


async def _send_password_reset_via_resend(payload: PasswordResetEmail) -> None:
    subject = "Reset your GradPilot password"
    body_text = (
        f"Hi {payload.student_name},\n\n"
        f"We received a request to reset your GradPilot password. "
        f"Open this link to choose a new password (expires in {payload.expires_minutes} minutes):\n\n"
        f"{payload.reset_url}\n\n"
        "If you did not request this, you can ignore this email.\n"
    )
    body_html = (
        f"<p>Hi {payload.student_name},</p>"
        f"<p>We received a request to reset your GradPilot password. "
        f"This link expires in <strong>{payload.expires_minutes} minutes</strong>.</p>"
        f'<p><a href="{payload.reset_url}">Reset your password</a></p>'
        f"<p>If you did not request this, you can ignore this email.</p>"
    )

    await _post_to_resend(to_email=payload.to_email, subject=subject, text=body_text, html=body_html)


async def send_deadline_reminder_email(payload: DeadlineReminderEmail) -> None:
    """Send one reminder email. Raises EmailNotConfiguredError if provider is missing."""

    require_email_provider()
    provider = (settings.email_provider or "").strip().lower()
    if provider == "resend":
        await _send_via_resend(payload)
        return
    raise EmailNotConfiguredError(f"Unsupported EMAIL_PROVIDER value: {settings.email_provider!r}")


async def _send_via_resend(payload: DeadlineReminderEmail) -> None:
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

    await _post_to_resend(to_email=payload.to_email, subject=subject, text=body_text, html=body_html)
