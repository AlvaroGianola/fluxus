<#
.SYNOPSIS
    Prueba de carga de Fluxus (Fase 9, ADR-0019) en un stack aislado con k6.
.DESCRIPTION
    Levanta el build de produccion (nginx + api + worker + Postgres), mailpit y k6 con
    compose.carga.yml, en el proyecto "fluxus-carga". Siembra usuarios SINTETICOS con 12
    meses de historia y corre carga/fluxus.js. No publica puertos; la base se borra al final.
    Resultado: carga/resultado.json y la salida de k6 en consola. No corre en CI.
.EXAMPLE
    ./scripts/carga.ps1                       # 50 usuarios virtuales, 4 minutos sostenidos
    ./scripts/carga.ps1 -Vus 20 -Duracion 2m
    ./scripts/carga.ps1 -Keep                 # deja el stack levantado
#>
[CmdletBinding()]
param(
    [int]$Vus = 50,
    [string]$Duracion = '4m',
    [switch]$Keep
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function New-Secret([int]$Bytes = 32) {
    $buffer = New-Object byte[] $Bytes
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($buffer)
    $rng.Dispose()
    return -join ($buffer | ForEach-Object { $_.ToString('x2') })
}

$env:FLUXUS_ENV_FILE = '.env.carga'
$env:FLUXUS_TAG = 'carga'
$env:VUS = "$Vus"
$env:DURACION = $Duracion
$env:CARGA_PASSWORD = "Carga$(New-Secret 8)9X"
$dc = @('compose', '-p', 'fluxus-carga', '-f', 'compose.yml', '-f', 'compose.carga.yml', '--profile', 'carga')

# Rate limit apagado: todos los usuarios virtuales salen de la IP de k6.
$reemplazos = @{
    'APP_ENV'            = 'carga'
    'APP_PUBLIC_URL'     = 'http://localhost:8080'
    'POSTGRES_PASSWORD'  = (New-Secret 24)
    'JWT_SECRET'         = (New-Secret 48)
    'OTP_SECRET'         = (New-Secret 48)
    'JWT_ACCESS_MINUTES' = '30'
    'RATE_LIMIT_ENABLED' = 'false'
    'DEV_SEED_PASSWORD'  = ''
}
$lineas = Get-Content (Join-Path $root '.env.example') | ForEach-Object {
    if ($_ -match '^([A-Z0-9_]+)=' -and $reemplazos.ContainsKey($Matches[1])) {
        "$($Matches[1])=$($reemplazos[$Matches[1]])"
    } else { $_ }
}
$utf8 = New-Object System.Text.UTF8Encoding $false
[System.IO.File]::WriteAllText((Join-Path $root '.env.carga'), (($lineas -join "`n") + "`n"), $utf8)

$codigo = 1
try {
    & docker @dc down -v --remove-orphans 2>$null | Out-Null
    & docker @dc up -d --build --wait db api worker web mailpit
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo levantar el stack de carga.' }
    Write-Host "Sembrando $Vus usuarios sinteticos (12 meses cada uno)..."
    & docker @dc exec -T -e CARGA_PASSWORD api python -m app.scripts.seed_carga --usuarios $Vus
    if ($LASTEXITCODE -ne 0) { throw 'Fallo la siembra de usuarios sinteticos.' }

    & docker @dc run --rm k6
    $codigo = $LASTEXITCODE
    Write-Host '--- recursos al terminar ---'
    & docker stats --no-stream @(& docker @dc ps -q)
}
finally {
    if (-not $Keep) {
        & docker @dc down -v --remove-orphans 2>$null | Out-Null
        Remove-Item (Join-Path $root '.env.carga') -ErrorAction SilentlyContinue
    }
}
exit $codigo
