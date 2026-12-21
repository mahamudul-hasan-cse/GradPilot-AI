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
| `APP_PUBLIC_URL` | Public base URL for unsubscribe links in emails (e.g. `https://api.gradpilot.ai`). |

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