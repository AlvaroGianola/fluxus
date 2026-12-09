#!/usr/bin/env bash
# Pruebas E2E (Fase 7, ADR-0017) en un stack aislado: build de producción + mailpit +
# Playwright (compose.e2e.yml, proyecto "fluxus-e2e"). No publica puertos ni toca la base
# de desarrollo: el volumen de la base se borra al terminar.
#   scripts/e2e.sh                     # todas las pruebas
#   scripts/e2e.sh tests/auth.spec.ts  # argumentos extra para "playwright test"
#   KEEP=1 scripts/e2e.sh              # deja el stack levantado para inspeccionarlo
# El informe queda en e2e/playwright-report (y las trazas de lo que falló en e2e/test-results).
set -euo pipefail
cd "$(dirname "$0")/.."

export FLUXUS_ENV_FILE=.env.e2e FLUXUS_TAG=e2e PW_ARGS="$*"
DC=(docker compose -p fluxus-e2e -f compose.yml -f compose.e2e.yml --profile e2e)

secreto() { od -An -N"$1" -tx1 /dev/urandom | tr -d ' \n'; }

# .env.e2e: copia de .env.example con secretos aleatorios (no se commitea: .gitignore .env.*)
sed -e "s|^APP_ENV=.*|APP_ENV=e2e|" \
    -e "s|^APP_PUBLIC_URL=.*|APP_PUBLIC_URL=http://localhost:8080|" \
    -e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(secreto 24)|" \
    -e "s|^JWT_SECRET=.*|JWT_SECRET=$(secreto 48)|" \
    -e "s|^OTP_SECRET=.*|OTP_SECRET=$(secreto 48)|" \
    -e "s|^RATE_LIMIT_ENABLED=.*|RATE_LIMIT_ENABLED=false|" \
    -e "s|^DEV_SEED_PASSWORD=.*|DEV_SEED_PASSWORD=|" \
    .env.example > .env.e2e

limpiar() {
  if [[ "${KEEP:-}" != "1" ]]; then
    "${DC[@]}" down -v --remove-orphans >/dev/null 2>&1 || true
    rm -f .env.e2e
  fi
}
trap limpiar EXIT

"${DC[@]}" down -v --remove-orphans >/dev/null 2>&1 || true
"${DC[@]}" up -d --build --wait db api worker web mailpit

# Fase 9: administrador sintético. Se crea activo directo en la base (sin correo) y se
# promueve con el script real (app.scripts.crear_admin), que así también queda probado.
export E2E_ADMIN_EMAIL="admin-e2e@example.com" E2E_ADMIN_PASSWORD="Admin$(secreto 8)9X"
"${DC[@]}" exec -T -e E2E_ADMIN_EMAIL -e E2E_ADMIN_PASSWORD api python - < e2e/preparar_admin.py
"${DC[@]}" exec -T api python -m app.scripts.crear_admin --email "$E2E_ADMIN_EMAIL"

# Fase 9: la IP del cliente no se puede falsificar con X-Forwarded-For (nginx lo pisa).
IP_FALSA=203.0.113.77
# 127.0.0.1 y no localhost: en el contenedor localhost resuelve a IPv6 y nginx escucha en IPv4.
"${DC[@]}" exec -T web wget -q -O /dev/null --header "X-Forwarded-For: $IP_FALSA" \
  "http://127.0.0.1:8080/api/health?control=ip-real" || true
linea=$("${DC[@]}" logs --no-log-prefix api 2>&1 | grep "control=ip-real" || true)
if [[ -z "$linea" ]]; then
  echo "Control de IP: no aparece el pedido en los logs de la API"; exit 1
fi
if grep -q "$IP_FALSA" <<<"$linea"; then
  echo "Control de IP: la API tomó la IP falsificada ($IP_FALSA)"; exit 1
fi
echo "Control de IP: OK (X-Forwarded-For del cliente ignorado)"

set +e
"${DC[@]}" run --rm playwright
codigo=$?
set -e
if [[ $codigo -ne 0 ]]; then
  echo "--- últimas líneas de la API ---"
  "${DC[@]}" logs --tail 80 api || true
fi
exit $codigo
