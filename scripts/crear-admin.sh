#!/usr/bin/env bash
# Promueve a ADMIN a un usuario activo que ya existe (Fase 9, ADR-0019).
# Uso: scripts/crear-admin.sh persona@ejemplo.com [compose.oracle.yml]
set -euo pipefail
cd "$(dirname "$0")/.."
email="${1:?Uso: scripts/crear-admin.sh <email> [overlay]}"
overlay="${2:-compose.oracle.yml}"
exec docker compose -f compose.yml -f "$overlay" exec -T api python -m app.scripts.crear_admin --email "$email"
