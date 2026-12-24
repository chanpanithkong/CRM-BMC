#!/bin/sh
# Every minute: encrypt finished WAL segments. Every day: a dump, a full physical copy and the uploaded files.
# Every month: restore the dump into a private cluster and check it (NFR-12, 13, 40, 41, SEC-18).
. /opt/backup/common.sh
umask 077

offsite() { # offsite <file under /backups>
  [ -z "${BACKUP_REMOTE:-}" ] || rclone copyto --s3-no-check-bucket "/backups/$1" "${BACKUP_REMOTE%/}/$1"
}

ship_wal() {
  for f in /wal/[0-9A-F]*; do
    [ -f "$f" ] || continue
    name="wal/$(basename "$f").gz.gpg"
    gzip -c "$f" | encrypt "/backups/$name" && offsite "$name" && rm "$f" || return 1
  done
}

# API logs: 90 days as files, then one year in the archive (SEC-29).
archive_logs() {
  for f in $(find /logs -name 'api-*.jsonl' -mtime +89 | sort); do
    name="logs/$(basename "$f").gz.gpg"
    gzip -c "$f" | encrypt "/backups/$name" && offsite "$name" && rm "$f" || return 1
  done
  find /backups/logs -type f -mtime +366 -delete
}

daily() {
  day=$1 stamp=$(date +%Y%m%d_%H%M%S)
  clean; rm -rf /work/out; mkdir -p /work/out
  before=$(psql -qAt -c 'SELECT count(*) FROM audit_events') || return 1
  pg_dump -Fc -f /work/out/crm.dump || return 1
  after=$(psql -qAt -c 'SELECT count(*) FROM audit_events') || return 1
  if [ ! -f "/state/restore_test_$(date +%Y%m)" ]; then
    verify /work/out/crm.dump || return 1
    [ "$RESTORED_EVENTS" -ge "$before" ] && [ "$RESTORED_EVENTS" -le "$after" ] || { log "restored row count is wrong"; return 1; }
    rm -f /state/restore_test_*; date -Iseconds > "/state/restore_test_$(date +%Y%m)"
    log "RESTORE TEST PASSED ($RESTORED_EVENTS audit events)"
    stop_cluster
  fi
  encrypt "/backups/daily/crm_$stamp.dump.gpg" < /work/out/crm.dump || return 1
  rm -rf /work/out
  pg_basebackup -D - -Ft -X fetch -c fast | gzip | encrypt "/backups/base/base_$stamp.tar.gz.gpg" || return 1
  tar -C /files -cf - . | gzip | encrypt "/backups/daily/files_$stamp.tar.gz.gpg" || return 1
  if ! ls /backups/monthly/crm_"$(date +%Y%m)"* >/dev/null 2>&1; then
    cp "/backups/daily/crm_$stamp.dump.gpg" "/backups/daily/files_$stamp.tar.gz.gpg" /backups/monthly/
  fi
  for f in "daily/crm_$stamp.dump.gpg" "daily/files_$stamp.tar.gz.gpg" "base/base_$stamp.tar.gz.gpg" $(cd /backups && ls monthly/*"$stamp"* 2>/dev/null); do
    offsite "$f" || return 1
  done
  # 35 daily, 12 monthly, and any minute of the last 7 days. Copies elsewhere are kept by the rules of that place.
  find /backups/daily -type f -mtime +34 -delete
  find /backups/monthly -type f -mtime +366 -delete
  find /backups/base /backups/wal -type f -mtime +7 -delete
  find /backups -name '*.part' -mtime +1 -delete
  echo "$day" > /state/last_day; date +%s > /state/last_success
  log "BACKUP DONE $stamp"
  [ -n "${BACKUP_REMOTE:-}" ] || log "WARNING: BACKUP_REMOTE is empty, so every copy is on this computer only"
}

[ -s "$PUBLIC_KEY" ] || { log "BACKUP STOPPED: no public key at $PUBLIC_KEY. See docs/RUNBOOK.md, Backups."; sleep 60; exit 1; }
chown postgres /wal  # the database writes here, this service takes away
mkdir -p /backups/daily /backups/monthly /backups/base /backups/wal /backups/logs
trap 'clean; exit 0' TERM INT
wait_until=0
while true; do
  ship_wal || log "BACKUP FAILED: change log not copied"
  today=$(date +%F)
  if [ "$(cat /state/last_day 2>/dev/null)" != "$today" ] && [ "$(date +%s)" -ge "$wait_until" ]; then
    daily "$today" || { log "BACKUP FAILED: trying again in 15 minutes"; clean; wait_until=$(($(date +%s) + 900)); }
    archive_logs || log "WARNING: old logs not archived; trying again with the next backup"
  fi
  sleep "${BACKUP_POLL_SECONDS:-60}" & wait $!
done
