#!/usr/bin/env bash
# Prueba de carga (Fase 9, ADR-0019) en un stack aislado: build de producción + mailpit + k6
# (compose.carga.yml, proyecto "fluxus-carga"). Siembra N usuarios SINTÉTICOS con 12 meses
# de historia y corre carga/fluxus.js. No publica puertos; la base se borra al terminar.
#   scripts/carga.sh                 # 50 usuarios virtuales, 4 minutos sostenidos
#   VUS=20 DURACION=2m scripts/carga.sh
#   KEEP=1 scripts/carga.sh          # deja el stack levantado
# Resultado: carga/resultado.json (resumen de k6) y la salida en consola.
set -euo pipefail
cd "$(dirname "$0")/.."

export FLUXUS_ENV_FILE=.env.carga FLUXUS_TAG=carga VUS="${VUS:-50}" DURACION="${DURACION:-4m}"
DC=(docker compose -p fluxus-carga -f compose.yml -f compose.carga.yml --profile carga)

secreto() { od -An -N"$1" -tx1 /dev/urandom | tr -d ' \n'; }
export CARGA_PASSWORD="Carga$(secreto 8)9X"

# Rate limit apagado: todos los usuarios virtuales salen de la misma IP (la de k6) y el
# límite por IP los frenaría a todos juntos; lo que se mide es la capacidad del servidor.
sed -e "s|^APP_ENV=.*|APP_ENV=carga|" \
    -e "s|^APP_PUBLIC_URL=.*|APP_PUBLIC_URL=http://localhost:8080|" \
    -e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(secreto 24)|" \
    -e "s|^JWT_SECRET=.*|JWT_SECRET=$(secreto 48)|" \
    -e "s|^OTP_SECRET=.*|OTP_SECRET=$(secreto 48)|" \
    -e "s|^JWT_ACCESS_MINUTES=.*|JWT_ACCESS_MINUTES=30|" \
    -e "s|^RATE_LIMIT_ENABLED=.*|RATE_LIMIT_ENABLED=false|" \
    -e "s|^DEV_SEED_PASSWORD=.*|DEV_SEED_PASSWORD=|" \
    .env.example > .env.carga

limpiar() {
  if [[ "${KEEP:-}" != "1" ]]; then
    "${DC[@]}" down -v --remove-orphans >/dev/null 2>&1 || true
    rm -f .env.carga
  fi
}
trap limpiar EXIT

"${DC[@]}" down -v --remove-orphans >/dev/null 2>&1 || true
"${DC[@]}" up -d --build --wait db api worker web mailpit
echo "Sembrando $VUS usuarios sintéticos (12 meses cada uno)…"
time "${DC[@]}" exec -T -e CARGA_PASSWORD api python -m app.scripts.seed_carga --usuarios "$VUS"

set +e
"${DC[@]}" run --rm k6
codigo=$?
set -e
echo "--- recursos al terminar ---"
docker stats --no-stream $("${DC[@]}" ps -q) || true
exit $codigo
