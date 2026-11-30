<#
.SYNOPSIS
    Carga datos SINTETICOS en la base de desarrollo (usuario dev@example.com).
    Requiere el entorno levantado (./scripts/dev.ps1 -Detach). Recrea el usuario cada vez.
#>
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Select-String -Path (Join-Path $root '.env') -Pattern '^DEV_SEED_PASSWORD=' -Quiet)) {
    throw 'Falta DEV_SEED_PASSWORD en .env. Corre ./scripts/dev.ps1 para agregarla.'
}
$ErrorActionPreference = 'Continue'
& docker compose -f compose.yml -f compose.dev.yml exec -T api python -m app.scripts.seed_dev
exit $LASTEXITCODE
