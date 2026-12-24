# Customer Relationship Management (CRM)

Built from the CRM SRS in `docs/`. **All five phases are done**: M01 Access, M02 Accounts, M03 Leads, M04 Pipeline, M05 Activities, M06 Quotations, M07 Preferences, M08 Campaigns, M09 Support, M10 Renewals, M11 Integration, M12 Governance, M13 Analytics.
On a development computer, messages to customers are only recorded: nothing is really sent.
See `docs/TRACEABILITY.md` for requirement → test, the choices made, and what is not built.

- **Frontend** (`frontend/`): Next.js 15, TypeScript, Tailwind, English and Khmer.
- **Backend** (`backend/`): FastAPI, async SQLAlchemy 2, Alembic, Argon2id, short-lived access tokens with rotating refresh cookies, authenticator codes, one role per branch, chained audit trail.
- **Database**: PostgreSQL 16 with row-level security; SQLite for local development.

## Run it locally (demo data)
Ports 8100 and 3100 are used so that other projects on 8000 and 3000 keep working. Run each part in its own PowerShell window, from the project folder.

Backend:
```powershell
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.main:app --port 8100
```
Frontend:
```powershell
cd frontend
npm install
$env:BACKEND_INTERNAL_URL = "http://127.0.0.1:8100"
npm run dev -- --port 3100
```
Open http://localhost:3100. A SQLite file `crm_dev.db` with fictional data is created on first start; delete it to start over. Do the same after an update that adds tables or columns.

### Demo logins (workspace `tonle`, development only)
| Role | Login | Password | Authenticator |
|---|---|---|---|
| Tenant administrator | admin@tonle.test | Admin@2026! | yes |
| Data steward | steward@tonle.test | Steward@2026! | |
| Data steward (second, approves erasures) | reviewer@tonle.test | Reviewer@2026! | |
| Sales representative | seller@tonle.test | Seller@2026! | |
| Sales manager | manager@tonle.test | Manager@2026! | yes |
| Campaign manager | marketer@tonle.test | Marketer@2026! | |
| Support agent | agent@tonle.test | Support@2026! | |
| Audit reviewer | auditor@tonle.test | Auditor@2026! | yes |
| Business analyst | analyst@tonle.test | Analyst@2026! | |

Roles marked "yes" scan a QR code with an authenticator app at their first sign-in.

## Tests
```powershell
cd backend
.venv\Scripts\python -m pytest -q
```
```powershell
cd frontend
npm run lint; npm run typecheck; npm run coverage
```
After `npm run build`, `npm run e2e` compares pictures of Khmer text in Chrome, and `npm run load-time` measures the pages (stop the website on port 3100 first; the API must run with demo data). If Khmer text is meant to look different, look at the new pictures in `e2e/khmer` after `$env:APPROVE = "1"; npm run e2e`.

The page tests use real answers of the API, kept in `frontend/tests/answers.json`. After changing an answer, record them again:
```powershell
cd backend
$env:RECORD_ANSWERS = "1"; .venv\Scripts\python -m pytest tests/test_page_answers.py; $env:RECORD_ANSWERS = ""
```
SQLite is used by default. To include the row-level security tests, migrate an empty PostgreSQL database with
`MIGRATION_DATABASE_URL`, give the `crm_app` role a password, then set `TEST_DATABASE_URL` (as `crm_app`) and
`TEST_OWNER_DATABASE_URL` (as the owner). Use a new database for each test file, as `.github/workflows/ci.yml` does.

## Deploy with Docker Compose
1. Copy `.env.example` to `.env` and fill in every secret.
2. Create the backup key: `docker compose run --rm backup-key`. Move the private key off this computer as described in `docs/RUNBOOK.md`.
3. `docker compose up --build -d`, then open http://localhost:8090 (set `COOKIE_SECURE=false` to try it without HTTPS).
4. Create the first workspace. It asks for the administrator's temporary password, which works for 7 days:
```powershell
docker compose run --rm migrate python -m app.cli create-tenant --slug myco --name "My Company" --city "Phnom Penh" --admin-email admin@example.com
```
### Sending email
Messages wait until a service is set. For email, set `MESSAGE_TRANSPORT=smtp` and the `SMTP_` values in `.env`, and make sure
`PUBLIC_ORIGIN` is the real address: it is used in the link that stops promotions. Other media (phone, Telegram) are not sent yet.

### Running it
- `docs/RUNBOOK.md`: backups, restore, monitoring, support access, moving from another system, virus scanner, updates and changing secrets.
- `docs/SECURITY_CHECKLIST.md`: which security rules are met and which are open.
- `docs/CONNECTORS.md`: website form, billing system and message provider.

Before going live, switch to `nginx/nginx.tls.conf` with real certificates and store `DATA_ENCRYPTION_KEY` apart from
the database backups: without it, contact addresses cannot be read.
