#!/bin/sh
# Healthy: a complete backup within 26 hours, the database can hand over its change log, and none waits longer than 15 minutes.
[ -f /state/last_success ] && [ $(($(date +%s) - $(cat /state/last_success))) -lt 93600 ] && [ -z "$(find /wal -name '[0-9A-F]*' -mmin +15 | head -1)" ] &&
  [ "$(psql -qAt -c "SELECT coalesce(last_failed_time > coalesce(last_archived_time, '-infinity'), false) FROM pg_stat_archiver")" = f ]
