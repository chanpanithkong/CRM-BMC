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
- `docker compose --profile monitoring up -d` adds Prometheus on http://localhost:9090 with alerts for errors over 2%, slow answers and piled-up work (`monitoring/alerts.yml`). To receive them by email or chat, add an Alertmanager.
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

## Changing secrets
- `POSTGRES_PASSWORD`: also run `ALTER ROLE crm_owner PASSWORD '...'`, because the variable only counts for a new database.
- `JWT_SECRET_KEY`: replace it every 90 days. Copy the current value to `JWT_PREVIOUS_SECRET_KEY`, put a new random value in `JWT_SECRET_KEY`, and run `docker compose up -d backend`. Nobody is signed out. After an hour, empty `JWT_PREVIOUS_SECRET_KEY` and run the command again. If the key leaked, leave the previous one empty from the start.
- The key of encrypted fields: put a new random value first in `FIELD_KEYS` (comma-separated), run `docker compose up -d`, then `docker compose run --rm migrate python -m app.cli reencrypt`. Keep older keys as long as you keep backups made with them.
- `DATA_ENCRYPTION_KEY` itself never changes: it also finds addresses without reading them, and that index cannot be rebuilt.
