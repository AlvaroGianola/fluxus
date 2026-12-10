#!/bin/sh
# Backups cifrados de Fluxus (Fase 10, ADR-0020). Corre en el servicio "backup".
#   backup.sh bucle               uno por día a las BACKUP_HORA (hora argentina)
#   backup.sh una-vez             uno ahora
#   backup.sh restaurar ARCHIVO   en una base aparte; la clave privada entra por stdin
#   backup.sh reemplazar          la base restaurada pasa a ser la de la app
# Se cifra con la clave PÚBLICA de age: con lo que hay en el servidor no se puede leer un
# backup. El volcado nunca toca el disco sin cifrar.
set -eu
set -o pipefail
umask 077
export TZ='<-03>3'
cd /backups

DIAS="${BACKUP_DIAS:-14}"
VERIF=fluxus_verificacion
RESTAURADA=fluxus_restauracion

sql() { psql -X -At -v ON_ERROR_STOP=1 -d "$1" -c "$2"; }
tablas() { sql "$1" "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'"; }
version() { sql "$1" "SELECT version_num FROM alembic_version"; }

# Ids de las cuentas eliminadas (sin datos personales), para reaplicar las bajas si se
# restaura. Se une con lo ya guardado y se descarta lo que tiene más de 30 días.
exportar_bajas() {
  desde=$(($(date +%s) - 30 * 86400))
  touch bajas.txt
  sql "$PGDATABASE" "SELECT id || ' ' || floor(extract(epoch FROM fecha))::bigint FROM baja_reciente" >.bajas.nuevas
  sort -u bajas.txt .bajas.nuevas | awk -v d="$desde" '$2 >= d' >.bajas.union
  mv .bajas.union bajas.txt
}

una_vez() {
  nombre="fluxus-$(date -u +%Y%m%dT%H%M%SZ).dump.age"
  terminar() {
    codigo=$?
    rm -f "/backups/${nombre:?}.parcial"
    dropdb --if-exists --force "$VERIF" 2>/dev/null || true
    if [ "$codigo" -ne 0 ]; then
      touch ULTIMO_ERROR
      echo "backup: FALLÓ" >&2
    else
      rm -f /backups/ULTIMO_ERROR
    fi
  }
  exec 9>.candado
  flock 9
  trap terminar EXIT

  # El mismo volcado va al archivo cifrado y a una base descartable: así se prueba en cada
  # backup que se puede restaurar, sin tener la clave privada en el servidor.
  dropdb --if-exists --force "$VERIF"
  createdb "$VERIF"
  tubo="/tmp/verificar.$$"
  mkfifo "$tubo"
  (
    codigo=0
    pg_restore --exit-on-error --no-owner -d "$VERIF" || codigo=$?
    cat >/dev/null # vacía el tubo para que tee no se corte
    exit "$codigo"
  ) <"$tubo" &
  pid=$!
  pg_dump -Fc "$PGDATABASE" | tee "$tubo" | age -r "$BACKUP_CLAVE_PUBLICA" -o "$nombre.parcial"
  wait "$pid"
  [ "$(version "$VERIF")" = "$(version "$PGDATABASE")" ]
  [ "$(tablas "$VERIF")" = "$(tablas "$PGDATABASE")" ]
  mv "$nombre.parcial" "$nombre"
  exportar_bajas

  if [ -n "${BACKUP_REMOTO:-}" ]; then
    rclone copy "$nombre" "$BACKUP_REMOTO"
    rclone copy bajas.txt "$BACKUP_REMOTO"
    rclone delete --min-age "${DIAS}d" --include 'fluxus-*.dump.age' "$BACKUP_REMOTO"
  fi
  # Copia en una carpeta de la PC (compose.personal.yml)
  if [ -n "${BACKUP_COPIA:-}" ]; then
    cp "$nombre" bajas.txt "$BACKUP_COPIA/"
    find "$BACKUP_COPIA" -maxdepth 1 -name 'fluxus-*.dump.age' -mtime "+$((DIAS - 1))" -delete
  fi
  # Recién acá, con el nuevo guardado, se borran los viejos.
  find /backups -name 'fluxus-*.dump.age' -mtime "+$((DIAS - 1))" -delete
  echo "backup: OK $nombre ($(wc -c <"$nombre") bytes), restauración verificada"
}

bucle() {
  echo "backup: uno por día a partir de las ${BACKUP_HORA:-3}:00"
  while true; do
    hoy=$(date +%F)
    hora=$(date +%H)
    if [ "${hora#0}" -ge "${BACKUP_HORA:-3}" ] && [ "$(cat .ultimo 2>/dev/null)" != "$hoy" ]; then
      # En otro proceso: dentro de un "if", set -e no corta ante un error.
      if "$0" una-vez; then echo "$hoy" >.ultimo; fi
    fi
    "$0" bajas || true
    sleep 3600 &
    wait $!
  done
}

restaurar() {
  archivo="/backups/$(basename "$1")"
  [ -f "$archivo" ] || { echo "no existe $archivo" >&2; exit 1; }
  dropdb --if-exists --force "$RESTAURADA"
  createdb "$RESTAURADA"
  # Solo la clave: PowerShell agrega un BOM y CRLF a lo que manda por stdin.
  sed -n 's/.*\(AGE-SECRET-KEY-[A-Z0-9-]*\).*/\1/p' | age -d -i - "$archivo" | pg_restore --exit-on-error --no-owner -d "$RESTAURADA"
  echo "restaurado en $RESTAURADA: migración $(version "$RESTAURADA"), $(tablas "$RESTAURADA") tablas, $(sql "$RESTAURADA" 'SELECT count(*) FROM usuario') usuarios"
}

reemplazar() {
  version "$RESTAURADA" >/dev/null
  vieja="${PGDATABASE}_antes_$(date -u +%Y%m%d%H%M%S)"
  psql -X -q -v ON_ERROR_STOP=1 -d postgres <<SQL
SELECT pg_terminate_backend(pid) FROM pg_stat_activity
  WHERE datname IN ('$PGDATABASE', '$RESTAURADA') \g /dev/null
BEGIN;
ALTER DATABASE "$PGDATABASE" RENAME TO "$vieja";
ALTER DATABASE "$RESTAURADA" RENAME TO "$PGDATABASE";
COMMIT;
SQL
  echo "$vieja"
}

trap 'exit 0' TERM INT
case "${1:-}" in
  bucle) bucle ;;
  una-vez) una_vez ;;
  bajas) exportar_bajas ;;
  listar) ls -l /backups ;;
  ids-bajas) cut -d' ' -f1 bajas.txt ;;
  restaurar) restaurar "${2:?falta el archivo}" ;;
  reemplazar) reemplazar ;;
  *) echo "uso: backup.sh bucle|una-vez|bajas|listar|ids-bajas|restaurar|reemplazar" >&2; exit 2 ;;
esac
