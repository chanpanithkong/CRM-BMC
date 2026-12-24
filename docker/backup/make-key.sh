#!/bin/sh
# Writes a new key pair to /keys. The private key must then leave this computer: whoever holds it can read every backup.
. /opt/backup/common.sh
[ ! -e /keys/backup.pub.asc ] || { echo "A key already exists. Move it away first; old backups need the old private key."; exit 1; }
gpg --batch --quiet --passphrase '' --quick-generate-key "CRM backup $(date +%F)" rsa3072 encrypt never
umask 077
gpg --batch --armor --export-secret-keys > /keys/backup.private.asc
gpg --batch --armor --export > /keys/backup.pub.asc
chmod 644 /keys/backup.pub.asc
echo "Made backup.pub.asc and backup.private.asc. Move backup.private.asc to a safe place off this computer now."
