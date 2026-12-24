# Deadline reminder emails

Students can opt in to email reminders for application workspace deadlines and saved scholarship deadlines. Reminders fire **14, 7, and 1** calendar days before each due date (one email per offset; duplicates are suppressed).

## Environment variables

Configure these on the API service (names only — never commit values):

| Variable | Purpose |
|----------|---------|
| `CRON_SECRET` | Shared secret for `POST /api/v1/applications/reminders/process` (`X-Cron-Secret` header). |
| `EMAIL_PROVIDER` | Set to `resend` to enable sending; use `none` to disable. |
| `RESEND_API_KEY` | Resend API key when `EMAIL_PROVIDER=resend`. |
| `EMAIL_FROM_ADDRESS` | Verified sender address in Resend (e.g. `GradPilot <reminders@yourdomain.com>`). |
| `WEB_APP_URL` | Public web app URL for unsubscribe links in emails (e.g. `https://app.gradpilot.ai` → `/unsubscribe?token=…`). |
| `APP_PUBLIC_URL` | Optional API base URL if `WEB_APP_URL` is not set. |

While `EMAIL_FROM_ADDRESS` uses Resend's test domain (`onboarding@resend.dev`), Resend delivers only to the Resend account owner. The API then reports `email_delivery_limited: true`, and the forgot-password page and reminder settings say that emails may not reach students yet. The notices disappear once the sender is on a verified domain.

If the provider is not configured, the cron endpoint returns **503** and does not mark reminders as sent.

## Student APIs

- `GET/PATCH /api/v1/notifications/deadline-email-preferences` — opt in or out.
- `GET /api/v1/notifications/deadline-reminders/preview` — upcoming sends for the signed-in user only.
- `POST /api/v1/notifications/unsubscribe?token=...` — one-click unsubscribe (no auth).
- `POST/DELETE /api/v1/scholarships/{id}/save-deadline` — save or remove a scholarship deadline for reminders.

## Cron

Schedule a job (Render cron, GitHub Actions, etc.) to call:

```http
POST /api/v1/applications/reminders/process
X-Cron-Secret: <CRON_SECRET>
```

Admins may also call this endpoint with a bearer token.

## Launch checklist

1. Create a [Resend](https://resend.com) account and verify your sending domain.
2. Set `EMAIL_FROM_ADDRESS` to an address on that domain.
3. Set `RESEND_API_KEY`, `EMAIL_PROVIDER=resend`, `CRON_SECRET`, and `APP_PUBLIC_URL`.
4. Point your scheduler at the process endpoint (daily is sufficient).

## Migration

`017_deadline_email_reminders` (revises `014_app_activity_meta`). PRs #12 and #13 use `015`/`016` off the same parent; reconcile the Alembic chain when those branches merge.

## Web UI

- **Settings → Notifications** — opt in/out of deadline emails.
- **Scholarships** — detail modal → save deadline for email reminders.
- **Applications** — reminder banner and workspace deadlines tab context when opted in.
- **`/unsubscribe?token=…`** — unsubscribe from email links (no login).