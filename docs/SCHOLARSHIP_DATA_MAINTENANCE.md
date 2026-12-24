# Scholarship data maintenance

The reviewed catalogue is `apps/api/app/data/scholarship_catalogue.json`. Each entry was checked against an official provider page and keeps the quotes it relies on under `evidence`.

- `action: "show"` entries hold the values for one row.
- `action: "hide"` entries take a row off the page and say why. `merge_into` also moves its applications and saved deadlines to another entry.
- `match_title` finds a row created by the old seed script. After the first import, rows are matched by `external_id`.

Never carry last year's date forward. If the provider has not published a date, leave it empty.

## Status comes from the dates

The API works out the status each time a scholarship is viewed, so rounds open and close without another import. The rules are in `scholarship_status` in `app/services/scholarship_verification.py`.

| Field | Meaning |
|-------|---------|
| `opens_on` | First day of the round. If `opens_text` is set, the last day of that published window |
| `opens_text` | The provider's wording when there is no exact day, such as `April 2027` |
| `deadline` | The one deadline that applies to everyone |
| `dates_vary_by` | `university`, `course` and so on, when each sets its own deadline. `deadline` must then be empty |
| `status_until` | Last day the stored status can be trusted. Used only to work out the status, never shown |
| `dates_note` | What the student needs to know about the dates |
| `deadline_status` | Starting point: `open`, `upcoming`, `unannounced` or `closed` |

- When the last known date passes, the row moves to "Dates not announced".
- An open row with no closing date at all moves there 90 days after it was last checked.
- Rows that were never checked and have an old deadline stay hidden.

## Import

```bash
cd apps/api
alembic upgrade head
python scripts/import_scholarship_catalogue.py          # dry run: prints every insert, update and hide
python scripts/import_scholarship_catalogue.py --apply  # saves the same changes
```

The import runs in one transaction and never deletes a row. Existing rows keep their ids, so applications and saved deadlines stay attached. A second run reports no changes. Rows that are not in the catalogue are listed and left alone.

To refresh the data, edit the JSON, update `checked_at`, and run the import again. If the number of shown rows changes, also update `SEED_SCHOLARSHIP_COUNT`, which the landing page falls back to when the database is unavailable.

## Health check

```bash
cd apps/api
python scripts/check_scholarship_data.py --skip-url-check   # ended rounds + staleness
python scripts/check_scholarship_data.py                    # also samples source URLs
```

- `ROUND_ENDED`: the last known round is over, so look up the next one
- `STALE`: `last_checked_at` is older than 90 days (configurable via `--stale-days`)
- `DEAD_LINK`: `source_url` returned HTTP ≥ 400

## API

`GET /api/v1/scholarships` returns open rounds first, then upcoming, then dates not announced. Each item has `status` and `status_label`. The landing page count uses the same list. Hidden rows are never returned.
