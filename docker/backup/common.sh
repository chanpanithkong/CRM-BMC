# Shared by backup.sh and restore.sh.
set -eu
set -o pipefail
PUBLIC_KEY=${PUBLIC_KEY:-/keys/backup.pub.asc}
export GNUPGHOME=/tmp/gnupg
mkdir -p "$GNUPGHOME" && chmod 700 "$GNUPGHOME"
log() { echo "$(date -Iseconds) $*"; }

# encrypt <target>: stdin, AES-256, for the holder of the private key. The final name appears only when complete.
encrypt() {
  gpg --batch --yes --quiet --trust-model always --cipher-algo AES256 --compress-algo none --recipient-file "$PUBLIC_KEY" --encrypt -o "$1.part" && mv "$1.part" "$1"
}

# A private PostgreSQL inside this container, reachable only through a socket in /work.
start_cluster() {
  chown -R postgres /work/cluster && chmod 700 /work/cluster
  su-exec postgres pg_ctl -s -w -t 3600 -D /work/cluster -l /work/cluster/server.log -o "-c listen_addresses='' -c unix_socket_directories=/work -c archive_mode=off -c hba_file=/work/hba.conf $*" start ||
    { tail -20 /work/cluster/server.log >&2; return 1; }
}
stop_cluster() { su-exec postgres pg_ctl -s -w -m fast -D /work/cluster stop || true; }
clean() { [ -f /work/cluster/postmaster.pid ] && stop_cluster; rm -rf /work/cluster /work/wal /work/hba.conf; }
inside() { env -u PGPASSWORD PGHOST=/work PGPORT=5432 PGUSER=crm_owner PGDATABASE=crm "$@"; }

# verify <dump>: restore it into a private cluster and check what came back.
verify() {
  clean
  mkdir -p /work/cluster && chown postgres /work /work/cluster
  echo "local all all trust" > /work/hba.conf; chown postgres /work/hba.conf
  su-exec postgres initdb -D /work/cluster -U crm_owner --auth=trust -E UTF8 >/dev/null || return 1
  start_cluster || return 1
  inside psql -qd postgres -c 'CREATE ROLE crm_app NOLOGIN' -c 'CREATE DATABASE crm' || return 1
  inside pg_restore --exit-on-error --no-publications -d crm "$1" || return 1
  check_cluster
}
check_cluster() {
  problems=$(inside psql -qAt -v ON_ERROR_STOP=1 -f /opt/backup/checks.sql) || return 1
  RESTORED_EVENTS=$(inside psql -qAt -c 'SELECT count(*) FROM audit_events') || return 1
  [ -z "$problems" ] || { echo "$problems" >&2; return 1; }
}
