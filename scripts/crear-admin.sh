#!/usr/bin/env bash
# Promueve a ADMIN a un usuario activo que ya existe (Fase 9, ADR-0019).
# Uso: scripts/crear-admin.sh persona@ejemplo.com [oracle|home]
set -euo pipefail
cd "$(dirname "$0")/.."
email="${1:?Uso: scripts/crear-admin.sh <email> [oracle|home]}"
source scripts/entorno.sh "${2:-oracle}"
exec "${DC[@]}" exec -T api python -m app.scripts.crear_admin --email "$email"
