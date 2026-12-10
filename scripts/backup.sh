#!/usr/bin/env bash
# Backup manual, o listado de los que hay (el diario lo hace solo el servicio "backup").
#   scripts/backup.sh oracle            uno ahora
#   scripts/backup.sh oracle listar
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/entorno.sh "${1:-}"
exec "${DC[@]}" exec -T backup backup.sh "${2:-una-vez}"
