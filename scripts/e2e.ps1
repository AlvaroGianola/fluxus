<#
.SYNOPSIS
    Corre las pruebas E2E de Fluxus (Fase 7, ADR-0017) en un stack aislado.
.DESCRIPTION
    Levanta el build de produccion (nginx + api + worker + Postgres), mailpit y Playwright
    con compose.e2e.yml, en el proyecto "fluxus-e2e". No publica puertos, no necesita Node
    en Windows y no toca la base de desarrollo: el volumen de la base se borra al terminar.
    El informe queda en e2e/playwright-report (abrir index.html).
.EXAMPLE
    ./scripts/e2e.ps1                          # todas las pruebas
    ./scripts/e2e.ps1 tests/auth.spec.ts       # argumentos extra para "playwright test"
    ./scripts/e2e.ps1 -Keep                    # deja el stack levantado para inspeccionarlo
#>
[CmdletBinding()]
param(
    [switch]$Keep,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$PlaywrightArgs
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$env:FLUXUS_ENV_FILE = '.env.e2e'
$env:FLUXUS_TAG = 'e2e'
$env:PW_ARGS = ($PlaywrightArgs -join ' ')
$dc = @('compose', '-p', 'fluxus-e2e', '-f', 'compose.yml', '-f', 'compose.e2e.yml', '--profile', 'e2e')

function New-Secret([int]$Bytes = 32) {
    $buffer = New-Object byte[] $Bytes
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($buffer)
    $rng.Dispose()
    return -join ($buffer | ForEach-Object { $_.ToString('x2') })
}

# .env.e2e: copia de .env.example con secretos aleatorios (ignorado por git: .env.*)
$reemplazos = @{
    'APP_ENV'            = 'e2e'
    'APP_PUBLIC_URL'     = 'http://localhost:8080'
    'POSTGRES_PASSWORD'  = (New-Secret 24)
    'JWT_SECRET'         = (New-Secret 48)
    'OTP_SECRET'         = (New-Secret 48)
    'RATE_LIMIT_ENABLED' = 'false'
    'DEV_SEED_PASSWORD'  = ''
}
$lineas = Get-Content (Join-Path $root '.env.example') | ForEach-Object {
    if ($_ -match '^([A-Z0-9_]+)=' -and $reemplazos.ContainsKey($Matches[1])) {
        "$($Matches[1])=$($reemplazos[$Matches[1]])"
    } else { $_ }
}
$utf8 = New-Object System.Text.UTF8Encoding $false
[System.IO.File]::WriteAllText((Join-Path $root '.env.e2e'), (($lineas -join "`n") + "`n"), $utf8)

$codigo = 1
try {
    & docker @dc down -v --remove-orphans 2>$null | Out-Null
    & docker @dc up -d --build --wait db api worker web mailpit
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo levantar el stack E2E.' }

    # Fase 9: administrador sintetico (activo directo en la base, promovido con el script real)
    $env:E2E_ADMIN_EMAIL = 'admin-e2e@example.com'
    $env:E2E_ADMIN_PASSWORD = "Admin$(New-Secret 8)9X"
    Get-Content (Join-Path $root 'e2e/preparar_admin.py') -Raw |
        & docker @dc exec -T -e E2E_ADMIN_EMAIL -e E2E_ADMIN_PASSWORD api python -
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear el administrador E2E.' }
    & docker @dc exec -T api python -m app.scripts.crear_admin --email $env:E2E_ADMIN_EMAIL
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo promover el administrador E2E.' }

    # Fase 9: la IP del cliente no se puede falsificar con X-Forwarded-For (nginx lo pisa)
    $ipFalsa = '203.0.113.77'
    & docker @dc exec -T web wget -q -O /dev/null --header "X-Forwarded-For: $ipFalsa" 'http://127.0.0.1:8080/api/health?control=ip-real'
    $linea = (& docker @dc logs --no-log-prefix api 2>&1 | Select-String 'control=ip-real' | Out-String)
    if (-not $linea.Trim()) { throw 'Control de IP: no aparece el pedido en los logs de la API.' }
    if ($linea.Contains($ipFalsa)) { throw "Control de IP: la API tomo la IP falsificada ($ipFalsa)." }
    Write-Host 'Control de IP: OK (X-Forwarded-For del cliente ignorado)'

    & docker @dc run --rm playwright
    $codigo = $LASTEXITCODE
    if ($codigo -ne 0) {
        Write-Host '--- ultimas lineas de la API ---'
        & docker @dc logs --tail 80 api
    }
    Write-Host "Informe: $(Join-Path $root 'e2e/playwright-report/index.html')"
}
finally {
    if (-not $Keep) {
        & docker @dc down -v --remove-orphans 2>$null | Out-Null
        Remove-Item (Join-Path $root '.env.e2e') -ErrorAction SilentlyContinue
    }
}
exit $codigo
