<#
.SYNOPSIS
    Corre lint y tests de backend y frontend dentro de los contenedores de desarrollo.
.EXAMPLE
    ./scripts/test.ps1              # todo
    ./scripts/test.ps1 -Backend     # solo backend
    ./scripts/test.ps1 -Frontend    # solo frontend
#>
[CmdletBinding()]
param(
    [switch]$Backend,
    [switch]$Frontend
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$composeArgs = @('compose', '-f', 'compose.yml', '-f', 'compose.dev.yml')
if (-not $Backend -and -not $Frontend) { $Backend = $true; $Frontend = $true }

if (-not (Test-Path (Join-Path $root '.env'))) {
    throw 'Falta .env. Corre primero ./scripts/dev.ps1 (lo crea solo).'
}

# docker escribe su progreso en stderr: en PowerShell 5.1 no debe cortar el script.
$ErrorActionPreference = 'Continue'
$failed = @()

if ($Backend) {
    Write-Host '== Backend: ruff + pytest ==' -ForegroundColor Cyan
    & docker @composeArgs run --rm --build api sh -c 'ruff check . && ruff format --check . && pytest'
    if ($LASTEXITCODE -ne 0) { $failed += 'backend' }
}

if ($Frontend) {
    Write-Host '== Frontend: eslint + tsc + vitest ==' -ForegroundColor Cyan
    & docker @composeArgs run --rm --build --no-deps web sh -c 'npm run lint && npm run typecheck && npm test'
    if ($LASTEXITCODE -ne 0) { $failed += 'frontend' }
}

if ($failed.Count -gt 0) {
    Write-Host "FALLO: $($failed -join ', ')" -ForegroundColor Red
    exit 1
}
Write-Host 'Todo en verde.' -ForegroundColor Green
exit 0
