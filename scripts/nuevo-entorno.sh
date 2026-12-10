#!/usr/bin/env bash
# Crea .env.<entorno> con secretos al azar (Fase 10). No pisa uno que ya exista.
# Uso: scripts/nuevo-entorno.sh oracle|home
set -euo pipefail
cd "$(dirname "$0")/.."
entorno="${1:?Uso: scripts/nuevo-entorno.sh oracle|home}"
[[ "$entorno" == oracle || "$entorno" == home ]] || { echo "entorno inválido" >&2; exit 2; }
destino=".env.$entorno"
[[ ! -e "$destino" ]] || { echo "$destino ya existe: no se toca" >&2; exit 1; }
secreto() { od -An -N"$1" -tx1 /dev/urandom | tr -d ' \n'; }
umask 077
sed -e "s|^APP_ENV=.*|APP_ENV=$entorno|" \
    -e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(secreto 24)|" \
    -e "s|^JWT_SECRET=.*|JWT_SECRET=$(secreto 48)|" \
    -e "s|^OTP_SECRET=.*|OTP_SECRET=$(secreto 48)|" \
    .env.produccion.example > "$destino"
echo "Listo: $destino. Completá los valores marcados con COMPLETAR."
