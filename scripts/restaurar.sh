#!/usr/bin/env bash
# Restaura un backup cifrado (Fase 10, ADR-0020). La clave privada de age entra por la
# entrada estándar y no se guarda en el servidor:
#   scripts/restaurar.sh oracle fluxus-AAAAMMDDTHHMMSSZ.dump.age < clave-privada.txt
# Con --probar restaura en una base aparte, muestra el resultado y no cambia nada de la app.
# Sin --probar: la base actual queda guardada con otro nombre y se vuelven a borrar las
# cuentas que se habían eliminado después del backup.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/entorno.sh "${1:-}"
archivo="${2:?falta el archivo (scripts/backup.sh $ENTORNO listar)}"
probar="${3:-}"
[[ -z "$probar" || "$probar" == --probar ]] || { echo "opción desconocida: $probar" >&2; exit 2; }

echo "== Restaurando $archivo en una base aparte (la app sigue funcionando)"
"${DC[@]}" exec -T backup backup.sh restaurar "$archivo"

if [[ "$probar" == --probar ]]; then
  "${DC[@]}" exec -T backup dropdb --force fluxus_restauracion
  echo "== Prueba OK: el backup se puede restaurar. No se cambió nada."
  exit 0
fi

"${DC[@]}" exec -T backup backup.sh bajas </dev/null || true
bajas=$("${DC[@]}" exec -T backup backup.sh ids-bajas </dev/null)
echo "== Cambiando la base (la app se detiene unos segundos)"
"${DC[@]}" stop web worker api
vieja=$("${DC[@]}" exec -T backup backup.sh reemplazar </dev/null)
"${DC[@]}" up -d --no-build --no-deps --wait api
"${DC[@]}" exec -T api python -m app.scripts.aplicar_bajas <<<"$bajas"
"${DC[@]}" up -d --no-build --wait
echo "== Listo. La base anterior quedó guardada como: $vieja"
echo "   Cuando confirmes que está todo bien, borrala:"
echo "   ${DC[*]} exec backup dropdb $vieja"
