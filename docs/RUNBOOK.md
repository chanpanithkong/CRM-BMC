# Runbook

Run every command in PowerShell from the project folder.

## Backups
The `backup` service copies the database and the uploaded files every day, and the change log at least every 10 minutes. It keeps 35 daily and 12 monthly copies, and enough to rebuild any moment of the last 7 days. Everything is encrypted (AES-256) before it is written. Once a month it restores a copy by itself and checks the totals of the quotes, the audit trail and the protection between workspaces.

### Before the first start
1. Make the key pair, once:
```powershell
docker compose run --rm backup-key
```
2. Move `backup-keys/backup.private.asc` off this computer: to a safe, and a second copy somewhere else. **Without it no backup can be read. With it, anyone can read them all.** Only `backup.pub.asc` stays.
3. In `.env`, set `BACKUP_REMOTE` to storage in another building, with its `BACKUP_REMOTE_` values. Turn on versioning or object lock there, so that nobody, this server included, can erase copies; it also keeps the audit trail in write-once form (SEC-23).
4. Keep `.env` in a password safe. `DATA_ENCRYPTION_KEY` is not in the backups, and without it contact addresses cannot be read.

### Is it working?
```powershell
docker compose ps backup
```
```powershell
docker compose logs --since 48h backup
```
Expect `healthy`, a `BACKUP DONE` line every day and `RESTORE TEST PASSED` every month. `unhealthy` means that there was no complete backup for 26 hours, or that the change log is not moving.

### Restore (practise this every quarter)
Put `backup.private.asc` back in `backup-keys` for the time of the work, and take it away afterwards. In production two people should agree first (SEC-18).

See what there is:
```powershell
docker compose run --rm --entrypoint "ls -R /backups" restore
```
Check a copy without changing anything:
```powershell
docker compose run --rm restore test /backups/daily/<name>.dump.gpg
```

**To go back to a moment**, for example just before a mistake, first rebuild it. The result is a new file, `/backups/restored_<time>.dump.gpg`; the running system is not touched:
```powershell
docker compose run --rm restore point-in-time "2026-12-31 14:30:00"
```

**To put a copy in place** on this server:
1. Stop the services that use the database:
```powershell
docker compose stop nginx frontend backend backup
```
2. Set the current database aside instead of deleting it:
```powershell
docker compose exec postgres psql -U crm_owner -d postgres -c "ALTER DATABASE crm RENAME TO crm_before_restore" -c "CREATE DATABASE crm"
```
3. Load the copy. It is checked, and nothing is kept if loading fails:
```powershell
docker compose run --rm restore database /backups/daily/<name>.dump.gpg
```
4. Start again:
```powershell
docker compose up -d
```
5. Sign in, compare a few records, and delete `crm_before_restore` only when you are sure.

**On a new server**: install Docker, copy the project, `.env` and the backups, start only `postgres`, then follow steps 3 and 4. Uploaded files go back into an empty store with `docker compose run --rm restore files /backups/daily/files_<time>.tar.gz.gpg` while `minio` is stopped.

## Watching the system
- `docker compose ps` shows the health of each part.
- Integration → Background work shows failing jobs. Administrators are told after three failures.
- `docker compose --profile monitoring up -d` adds dashboards on http://localhost:3300 (set `GRAFANA_PASSWORD` in `.env` first; the user is `admin`) and Prometheus on http://localhost:9090 with alerts for errors over 2%, slow answers and piled-up work (`monitoring/alerts.yml`). To receive them by email or chat, add an Alertmanager.
- Every error shows a request number. Find it with `docker compose logs backend | Select-String <number>`. Logs hold no names, addresses or search texts.

- Logs of the API are kept as one file per day for 90 days, then encrypted for one more year in the backups under `logs/`. The other services keep their last 500 MB. To search the older days:
```powershell
docker compose exec backend sh -c "grep -h <request number> logs/*.jsonl"
```

## Virus scanner
`clamav` needs about 1.5 GB of memory and some minutes at its first start. Uploads are refused while it cannot answer. To run without it, set `CLAMAV_HOST=` in `.env` and stop the service.

## Updating
Tell people at least 72 hours ahead when the system will stop. Everyone gets a notification in the app; a second notice replaces the first. The time is Phnom Penh time. For work that cannot wait, add `--urgent`.
```powershell
docker compose run --rm migrate python -m app.cli announce-maintenance --start "2026-12-30 22:00" --minutes 60
```
Take a look at `docker compose logs backup` first: there must be a backup from today. Then `docker compose up --build -d`. Database changes run before the new version starts.

After the update to this version everybody signs in once more, because the session cookies have a new name.

## Nobody can sign in as administrator any more
A temporary password works for 7 days. After that, an administrator gives a new one under Access → Users. If the only administrator is locked out, make a new temporary password here. It asks for it, ends that person's sessions, and leaves the authenticator as it is:
```powershell
docker compose run --rm migrate python -m app.cli reset-password --slug myco --email admin@example.com
```
Make sure first that the request really comes from that person. The person gets a notice, and the access events show it.

## Support access for an operator (SEC-33)
Nobody outside a workspace sees its data without the approval of its administrator. Ask, with a reason:
```powershell
docker compose run --rm migrate python -m app.cli request-support --slug myco --operator dara@example.com --reason "Ticket 12: the import fails"
```
The administrator gets a notification and decides under Access → Support access: which branch, what may be seen, for how many hours (at most 24), and whether changes are allowed. After the approval, make the link. It works once, for a few minutes:
```powershell
docker compose run --rm migrate python -m app.cli open-support --slug myco --operator dara@example.com
```
Everything done is in the audit trail of the customer, who can end the access at any time. This controls the app, not the server: a person with the database password can still read the database.

## Moving from another system
Import under Integration → Imports, in this order: contacts, deals, agreements, then consent. Each kind has a template to download.
1. Always use the same source name for the same old system. It prevents doubles.
2. Enter the totals of the old system (rows, USD, KHR). If the file does not add up to them, nothing at all is imported.
3. Correct rejected rows in a file of their own and import that.

**A finished import cannot be undone with a button.** Practise with a copy, and make a backup before the real one. Imported won deals are not sent to billing. Imported addresses still have to be verified, and consent that the old system does not know stays unknown, so no promotions go out.

## A database of its own for a large customer (NFR-18)
1. Create an empty PostgreSQL 16 database and the role `crm_app` on that server. Take a backup, and tell people about the pause.
2. Create the tables there, as the owner of the new database:
```powershell
docker compose run --rm -e MIGRATION_DATABASE_URL="postgresql+asyncpg://crm_owner:<password>@<host>:5432/<name>" migrate
```
3. Stop the app, so that nothing changes during the copy:
```powershell
docker compose stop nginx frontend backend
```
4. Copy. Everything is copied and compared, or nothing:
```powershell
docker compose run --rm -e TARGET_DATABASE_URL="postgresql+asyncpg://crm_owner:<password>@<host>:5432/<name>" migrate python -m app.cli copy-tenant --slug myco
```
5. Put the printed `TENANT_DATABASES` line in `.env`, with the address for `crm_app`, and run `docker compose up -d`.

From then on:
- The `backup` service copies only the shared database. **Set up backups of the new one yourself.**
- Repeat step 2 for it at every update, and `reencrypt` with its `MIGRATION_DATABASE_URL` when you replace a field key.
- The old rows stay in the shared database, unused. Remove them only after a good backup of the new one.
- If that database is down, only this customer waits; the alert `DedicatedDatabaseDown` tells you.

## Changing secrets
- `POSTGRES_PASSWORD`: also run `ALTER ROLE crm_owner PASSWORD '...'`, because the variable only counts for a new database.
- `JWT_SECRET_KEY`: replace it every 90 days. Copy the current value to `JWT_PREVIOUS_SECRET_KEY`, put a new random value in `JWT_SECRET_KEY`, and run `docker compose up -d backend`. Nobody is signed out. After an hour, empty `JWT_PREVIOUS_SECRET_KEY` and run the command again. If the key leaked, leave the previous one empty from the start.
- The key of encrypted fields: put a new random value first in `FIELD_KEYS` (comma-separated), run `docker compose up -d`, then `docker compose run --rm migrate python -m app.cli reencrypt`. Keep older keys as long as you keep backups made with them.
- `DATA_ENCRYPTION_KEY` itself never changes: it also finds addresses without reading them, and that index cannot be rebuilt.
