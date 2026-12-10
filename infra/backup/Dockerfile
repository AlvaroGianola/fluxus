# Backups cifrados (Fase 10, ADR-0020). pg_dump tiene que ser de la misma versión que la base.
FROM postgres:16-alpine
RUN apk add --no-cache age rclone && mkdir /backups && chown postgres:postgres /backups
COPY --chmod=755 backup.sh /usr/local/bin/backup.sh
USER postgres
ENTRYPOINT ["backup.sh"]
CMD ["bucle"]
