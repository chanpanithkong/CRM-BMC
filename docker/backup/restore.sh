#!/bin/sh
# Restores need the private key, mounted at /private/backup.private.asc. See docs/RUNBOOK.md.
#   restore.sh test <dump.gpg>            restore into a private cluster and check it; changes nothing
#   restore.sh database <dump.gpg>        load a dump into the empty database of the running stack
#   restore.sh files <files.tar.gz.gpg>   put uploaded files back (stop minio first)
#   restore.sh point-in-time "2026-12-31 14:30:00"
#                                         rebuild the database as it was then, Phnom Penh time, and write that as a new encrypted dump
. /opt/backup/common.sh
umask 077
trap clean EXIT
gpg --batch --quiet --import /private/backup.private.asc
decrypt() { gpg --batch --quiet --decrypt "$1"; }
case "${1:-}" in
  test)
    decrypt "$2" > /tmp/input.dump
    verify /tmp/input.dump; rm /tmp/input.dump
    log "RESTORE TEST PASSED ($RESTORED_EVENTS audit events)" ;;
  database)
    [ "$(psql -qAt -c "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'")" = 0 ] || { echo "The database is not empty. Nothing was changed."; exit 1; }
    decrypt "$2" | pg_restore --exit-on-error --single-transaction --no-publications -d "$PGDATABASE"
    problems=$(psql -qAt -v ON_ERROR_STOP=1 -f /opt/backup/checks.sql); [ -z "$problems" ] || { echo "$problems"; exit 1; }
    log "DATABASE RESTORED" ;;
  files)
    [ -z "$(ls -A /files)" ] || { echo "/files is not empty. Nothing was changed."; exit 1; }
    decrypt "$2" | tar -xzf - -C /files; log "FILES RESTORED" ;;
  point-in-time)
    target=$(date -d "$2" +%Y%m%d_%H%M%S) || { echo "Write the time like 2026-12-31 14:30:00"; exit 1; }
    base=$(cd /backups/base && ls | while read -r f; do s=${f#base_}; s=${s%%.*}; [ "$(printf '%s\n%s\n' "$s" "$target" | sort | head -1)" = "$s" ] && echo "$f"; done | sort | tail -1)
    [ -n "$base" ] || { echo "No full copy from before $2"; exit 1; }
    mkdir -p /work/cluster /work/wal
    decrypt "/backups/base/$base" | tar -xzf - -C /work/cluster
    for f in /backups/wal/*.gpg; do [ -f "$f" ] && decrypt "$f" | gunzip > "/work/wal/$(basename "$f" .gz.gpg)"; done
    chown -R postgres /work
    echo "local all all trust" > /work/hba.conf; chown postgres /work/hba.conf
    touch /work/cluster/recovery.signal
    # Recovery refuses to start with fewer connections than the original database had.
    connections=$(pg_controldata /work/cluster | sed -n 's/^max_connections setting: *//p')
    start_cluster "-c max_connections=$connections -c restore_command='cp /work/wal/%f %p' -c recovery_target_time='$2' -c recovery_target_action=promote"
    until [ "$(inside psql -qAt -c 'SELECT pg_is_in_recovery()')" = f ]; do sleep 1; done
    check_cluster || echo "The rebuilt data has the problems above. Look at them before you use it."
    out="/backups/restored_$target.dump.gpg"
    inside pg_dump -Fc | encrypt "$out"
    log "REBUILT as of $2 ($RESTORED_EVENTS audit events): $out" ;;
  *) sed -n '2,8p' "$0"; exit 2 ;;
esac
