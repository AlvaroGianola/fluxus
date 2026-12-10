# Lo incluyen (source) los scripts de producción: prepara DC, el comando de docker compose
# del entorno. Uso: source scripts/entorno.sh oracle|home
case "${1:-}" in
  oracle | home) ENTORNO="$1" ;;
  *) echo "entorno inválido: '${1:-}' (oracle u home)" >&2; exit 2 ;;
esac
export FLUXUS_ENV_FILE=".env.$ENTORNO"
ESTADO=".despliegue-$ENTORNO" # versión desplegada (SHA del commit)
[[ -f "$FLUXUS_ENV_FILE" ]] || { echo "falta $FLUXUS_ENV_FILE (scripts/nuevo-entorno.sh $ENTORNO)" >&2; exit 1; }
if [[ -z "${FLUXUS_TAG:-}" && -f "$ESTADO" ]]; then FLUXUS_TAG=$(<"$ESTADO"); fi
export FLUXUS_TAG="${FLUXUS_TAG:-local}"
DC=(docker compose -p "fluxus-$ENTORNO" --env-file "$FLUXUS_ENV_FILE"
  -f compose.yml -f compose.prod.yml -f "compose.$ENTORNO.yml")
