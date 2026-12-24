# GradPilot admin console

Operators use the in-app admin area to support students and maintain catalogue data without raw SQL for routine tasks.

## URLs (web)

| Path | Purpose |
|------|---------|
| `/admin` | Overview counts and links to each section |
| `/admin/users` | Searchable user list |
| `/admin/users/[id]` | Account detail, activate/deactivate, role change |
| `/admin/scholarships` | Catalogue search, edit deadlines and visibility |
| `/admin/ingestion` | University ingestion pipeline dashboard |
| `/admin/applications` | Application workspace analytics |
| `/admin/profile-intelligence` | Profile AI analytics |

Middleware allows `/admin/*` only when the signed-in user has `role === "admin"`. API routes under `/api/v1/admin/*` require a Bearer token for an admin user (`get_current_admin_user`).

## Granting admin access (Neon / Postgres)

After deploy, promote an existing account:

```sql
UPDATE users SET role = 'admin' WHERE email = 'you@example.com';
```

Sign out and sign in again so the JWT and session pick up the new role. Then open `/admin`.

## API endpoints

| Method | Path | Notes |
|--------|------|-------|
| `GET` | `/api/v1/admin/overview` | User, application, and scholarship counts |
| `GET` | `/api/v1/admin/users` | Paginated; `q` searches email and name |
| `GET` | `/api/v1/admin/users/{id}` | Profile summary and activity hints (no passwords) |
| `PATCH` | `/api/v1/admin/users/{id}` | `is_active`, `role` (`student` \| `admin`); cannot demote or deactivate self |
| `GET` | `/api/v1/admin/scholarships` | Paginated; `q`, `deadline_status` filters |
| `PATCH` | `/api/v1/admin/scholarships/{id}` | Operator fields; validates against catalogue rules (migration 020 / `deadline_status`) |

Existing operator dashboards (`/api/v1/ingestion/*`, `/api/v1/applications/analytics`, `/api/v1/profile/analyze/analytics`) also require admin auth; the web app sends `Authorization: Bearer` via `src/lib/admin-api.ts`.

## Safety rules

- Admins cannot set their own `role` to `student` or `is_active` to `false` through the API.
- Scholarship edits enforce the same date honesty rules as `scholarship_catalogue.json` import (`deadline_status`, `opens_on`, `deadline`, `dates_vary_by`).
- Visibility in the student catalogue maps to `scholarships.is_active` (there is no separate `is_hidden` column).

## Local verification

```bash
cd apps/api && pytest tests/test_admin_endpoints.py -q
cd apps/web && npm run lint
```

Log in as an admin locally, confirm `/admin/users` loads and a scholarship edit persists.