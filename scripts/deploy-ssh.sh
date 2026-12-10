#!/usr/bin/env bash
# Comando forzado de la clave SSH de GitHub Actions (~/.ssh/authorized_keys):
#   command="/opt/fluxus/scripts/deploy-ssh.sh",restrict ssh-ed25519 AAAA... github-actions
# Con esa clave solo se puede desplegar un commit de main: no abre una consola.
set -euo pipefail
sha="${SSH_ORIGINAL_COMMAND:-}"
[[ "$sha" =~ ^[0-9a-f]{40}$ ]] || { echo "solo se acepta el SHA de un commit" >&2; exit 2; }
exec "$(dirname "$0")/deploy.sh" oracle "$sha"
