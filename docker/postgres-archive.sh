#!/bin/sh
# PostgreSQL archive_command: archive.sh <path> <file>. Succeeds only once the segment is safely in /wal.
set -eu
if [ -f "/wal/$2" ]; then exec cmp -s "$1" "/wal/$2"; fi
cp "$1" "/wal/.$2.part"
sync "/wal/.$2.part"
mv "/wal/.$2.part" "/wal/$2"
