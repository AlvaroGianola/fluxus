#!/usr/bin/env bash
# Escaneo de seguridad con OWASP ZAP (Fase 10, ADR-0020) contra un stack local descartable:
#   1. la web, sin sesión (rastreo + ataque);
#   2. la API, con sesión, a partir de su OpenAPI (ataque).
# Solo ataca los contenedores propios. Informes en zap/informe/ (no se commitean).
# Termina con error si hay alguna alerta ALTA.
set -euo pipefail
cd "$(dirname "$0")/.."

export FLUXUS_ENV_FILE=.env.zap FLUXUS_TAG=zap
DC=(docker compose -p fluxus-zap -f compose.yml -f compose.e2e.yml -f compose.zap.yml --profile zap)
secreto() { od -An -N"$1" -tx1 /dev/urandom | tr -d ' \n'; }
sed -e "s|^APP_ENV=.*|APP_ENV=zap|" \
    -e "s|^APP_PUBLIC_URL=.*|APP_PUBLIC_URL=http://localhost:8080|" \
    -e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(secreto 24)|" \
    -e "s|^JWT_SECRET=.*|JWT_SECRET=$(secreto 48)|" \
    -e "s|^OTP_SECRET=.*|OTP_SECRET=$(secreto 48)|" \
    -e "s|^JWT_ACCESS_MINUTES=.*|JWT_ACCESS_MINUTES=240|" \
    -e "s|^RATE_LIMIT_ENABLED=.*|RATE_LIMIT_ENABLED=false|" \
    .env.example > .env.zap

limpiar() {
  "${DC[@]}" down -v --remove-orphans >/dev/null 2>&1 || true
  rm -f .env.zap zap/openapi.json
}
trap limpiar EXIT

mkdir -p zap/informe
chmod 777 zap zap/informe 2>/dev/null || true # ZAP corre con otro usuario
"${DC[@]}" down -v --remove-orphans >/dev/null 2>&1 || true
"${DC[@]}" up -d --build --wait db api web mailpit

preparado=$("${DC[@]}" exec -T api python - < zap/preparar.py)
# La primera clave es el token; el resto, el OpenAPI.
export ZAP_TOKEN="Bearer $(sed -E 's/^\{"token": "([^"]+)".*/\1/' <<<"$preparado")"
sed -E 's/^\{"token": "[^"]+", "openapi": (.*)\}$/\1/' <<<"$preparado" > zap/openapi.json

set +e
echo "== 1. Web, sin sesión"
ZAP_TOKEN="" "${DC[@]}" run --rm zap zap-full-scan.py -t http://localhost:8080 -m 2 -T 20 \
  -c reglas.tsv -r informe/web.html -J informe/web.json
echo "== 2. API, con sesión"
"${DC[@]}" run --rm zap zap-api-scan.py -t openapi.json -f openapi -O http://localhost:8080 -T 40 \
  -c reglas.tsv -r informe/api.html -J informe/api.json
set -e

echo "== Errores 500 de la API durante el escaneo:"
"${DC[@]}" logs --no-log-prefix api | grep -c '" 500 ' || true
altas=0
for f in web api; do
  [[ -s "zap/informe/$f.json" ]] || { echo "falta el informe de $f" >&2; exit 1; }
  altas=$((altas + $(grep -c '"riskcode": *"3"' "zap/informe/$f.json" || true)))
done
echo "== Alertas altas: $altas"
[[ "$altas" -eq 0 ]]
