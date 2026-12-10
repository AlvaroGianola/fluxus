#!/usr/bin/env bash
# Despliega una versión ya publicada en GHCR (Fase 10, ADR-0020).
#   scripts/deploy.sh oracle <sha de 40 caracteres>
# Pasos: backup -> imágenes nuevas -> arranque -> control de salud. Si algo falla después
# de empezar a cambiar, vuelve a la versión anterior. La base NO vuelve atrás: cada migración
# tiene que ser compatible con la versión anterior; si no, scripts/restaurar.sh.
#
# Ensayo local (imágenes ya construidas, sin tocar git): ENSAYO=1 scripts/deploy.sh oracle <tag>
set -euo pipefail
cd "$(dirname "$0")/.."

levantar() {
  "${DC[@]}" up -d --no-build --wait --wait-timeout 300 --remove-orphans || return 1
  if [[ -n "$recrear" ]]; then # compose no se entera si solo cambió un archivo montado
    "${DC[@]}" up -d --no-build --no-deps --force-recreate --wait web "$proxy" || return 1
  fi
  # Control de punta a punta: nginx -> API -> base, y que sea la versión esperada.
  local salud
  for _ in 1 2 3 4 5 6; do
    salud=$("${DC[@]}" exec -T web wget -q -O - http://127.0.0.1:8080/api/health) || salud=""
    if grep -q '"status":"ok"' <<<"$salud" && grep -q "\"version\":\"$FLUXUS_TAG\"" <<<"$salud"; then
      return 0
    fi
    sleep 5
  done
  echo "control de salud: respuesta inesperada: ${salud:-ninguna}" >&2
  return 1
}

usar() { # deja el código y las imágenes en la versión $1
  if [[ -z "${ENSAYO:-}" ]]; then
    git checkout --quiet --detach "$1" || return 1
  fi
  FLUXUS_TAG="$1"
  # shellcheck source=scripts/entorno.sh
  source scripts/entorno.sh "$entorno"
}

limpiar_imagenes() { # solo las nuestras; quedan la actual y la anterior (para volver)
  local registro img
  registro=$(sed -n 's/^FLUXUS_REGISTRY=//p' "$FLUXUS_ENV_FILE")
  [[ -n "$registro" && -z "${ENSAYO:-}" ]] || return 0
  for img in $(docker images --format '{{.Repository}}:{{.Tag}}' | grep "^$registro/" || true); do
    [[ "${img##*:}" == "$1" || "${img##*:}" == "$2" ]] || docker image rm "$img" >/dev/null || true
  done
}

main() {
  entorno="${1:?Uso: scripts/deploy.sh oracle|home <sha>}"
  local nueva="${2:?falta el SHA}" anterior=""
  if [[ -z "${ENSAYO:-}" ]]; then
    [[ "$nueva" =~ ^[0-9a-f]{40}$ ]] || { echo "el SHA tiene que ser el completo (40 caracteres)" >&2; exit 2; }
  else
    [[ "$nueva" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "tag inválido" >&2; exit 2; }
  fi
  if [[ "$(uname -s)" == Linux ]]; then # en Git Bash flock no funciona
    exec 9>".despliegue.candado"
    flock -n 9 || { echo "ya hay un despliegue en curso" >&2; exit 1; }
  fi

  source scripts/entorno.sh "$entorno"
  [[ -f "$ESTADO" ]] && anterior=$(<"$ESTADO")
  if grep -Eq '^[^#].*COMPLETAR' "$FLUXUS_ENV_FILE"; then
    echo "quedan valores COMPLETAR en $FLUXUS_ENV_FILE" >&2; exit 1
  fi
  if [[ -z "${ENSAYO:-}" ]]; then
    git fetch --quiet origin main
    git merge-base --is-ancestor "$nueva" origin/main || { echo "$nueva no está en main" >&2; exit 1; }
  fi

  proxy=caddy recrear=""
  [[ "$entorno" == home ]] && proxy=cloudflared
  if [[ -n "$anterior" && -z "${ENSAYO:-}" ]] \
    && ! git diff --quiet "$anterior" "$nueva" -- infra/caddy infra/nginx; then
    recrear=1
  fi

  if [[ -n "$anterior" ]]; then
    echo "== Backup previo"
    "${DC[@]}" exec -T backup backup.sh una-vez || { echo "el backup falló: no se despliega" >&2; exit 1; }
  fi

  echo "== Versión $nueva (antes: ${anterior:-ninguna})"
  if usar "$nueva" \
    && { [[ -n "${ENSAYO:-}" ]] || "${DC[@]}" pull --quiet; } \
    && levantar; then
    echo "$nueva" >"$ESTADO"
    limpiar_imagenes "$nueva" "$anterior"
    echo "== Desplegada $nueva"
    return 0
  fi

  echo "== FALLÓ $nueva" >&2
  "${DC[@]}" logs --tail 40 api web >&2 || true
  if [[ -z "$anterior" ]]; then
    echo "no hay una versión anterior a la cual volver" >&2
    return 1
  fi
  echo "== Volviendo a $anterior" >&2
  if usar "$anterior" && levantar; then
    echo "== Se volvió a $anterior: la app sigue online con la versión anterior" >&2
  else
    echo "== TAMPOCO arrancó $anterior: hay que revisar el servidor a mano" >&2
  fi
  return 1
}

# Todo está en funciones: git checkout puede cambiar este archivo mientras corre.
main "$@"
exit $?
