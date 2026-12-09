<#
.SYNOPSIS
    Promueve a ADMIN a un usuario activo que ya existe (Fase 9, ADR-0019).
.DESCRIPTION
    La persona se registra y activa la cuenta como cualquier usuario; despues se corre esto.
    -Overlay elige el entorno: compose.dev.yml (por defecto), compose.home.yml o compose.oracle.yml.
.EXAMPLE
    ./scripts/crear-admin.ps1 -Email persona@ejemplo.com
#>
param(
    [Parameter(Mandatory = $true)][string]$Email,
    [string]$Overlay = 'compose.dev.yml'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$ErrorActionPreference = 'Continue'
& docker compose -f compose.yml -f $Overlay exec -T api python -m app.scripts.crear_admin --email $Email
exit $LASTEXITCODE
