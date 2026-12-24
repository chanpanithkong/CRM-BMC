FROM postgres:16.16-alpine@sha256:e7642ac3e515e24afb33f63eb6a21f3326e4c0ae6110129f5ef206ee48502c93
RUN apk add --no-cache gnupg rclone
COPY *.sh checks.sql /opt/backup/
# No /files or /logs here: Docker would give the owner of that empty folder to the new volumes of minio and the API, and they could not write.
RUN sed -i 's/\r$//' /opt/backup/* && chmod 755 /opt/backup /opt/backup/*.sh && mkdir -p /backups /work /state /wal && chown postgres /wal
ENTRYPOINT []
CMD ["/opt/backup/backup.sh"]
