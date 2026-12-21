# Scholarship data maintenance

Verified scholarship records live in `apps/api/app/data/verified_scholarships.py`. Each row must include:

- `external_id` — stable key for idempotent imports
- `source_url` — official provider page checked for eligibility and deadlines
- `last_checked_at` — UTC timestamp of verification (never guess future deadlines)

## Import (idempotent)

```bash
cd apps/api
alembic upgrade head
python scripts/import_verified_scholarships.py --dry-run
python scripts/import_verified_scholarships.py
```

Legacy seed rows without `external_id` are **deactivated**, not deleted, so saved applications keep their foreign keys.

## Health check

```bash
cd apps/api
python scripts/check_scholarship_data.py --skip-url-check   # deadlines + staleness
python scripts/check_scholarship_data.py                    # also samples source URLs
```

Flags:

- `ACTIVE_PAST_DEADLINE` — active row with a passed deadline still marked open
- `STALE` — `last_checked_at` older than 90 days (configurable via `--stale-days`)
- `DEAD_LINK` — `source_url` returned HTTP ≥ 400

## API listing behaviour

`GET /api/v1/scholarships` hides closed or past-deadline entries by default. Pass `include_expired=true` to show archived cycles.

Response fields `is_expired` and `is_stale` are computed server-side for the UI.