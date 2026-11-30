<#
.SYNOPSIS
    Levanta el entorno de desarrollo de Fluxus (compose.yml + compose.dev.yml).
.EXAMPLE
    ./scripts/dev.ps1            # levanta todo (en primer plano)
    ./scripts/dev.ps1 -Detach    # levanta todo en segundo plano
    ./scripts/dev.ps1 -Down      # apaga los contenedores
    ./scripts/dev.ps1 -Reset     # apaga y BORRA la base local (pide confirmacion)
#>
[CmdletBinding()]
param(
    [switch]$Detach,
    [switch]$Down,
    [switch]$Reset,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$composeArgs = @('compose', '-f', 'compose.yml', '-f', 'compose.dev.yml')

function Test-DockerRunning {
    $ErrorActionPreference = 'Continue'
    $null = & docker info 2>&1
    return ($LASTEXITCODE -eq 0)
}

function New-Secret([int]$Bytes = 32) {
    $buffer = New-Object byte[] $Bytes
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($buffer)
    $rng.Dispose()
    return -join ($buffer | ForEach-Object { $_.ToString('x2') })
}

# Variables que se generan al azar en vez de copiarse de .env.example.
$secretKeys = @{ 'POSTGRES_PASSWORD' = 32; 'JWT_SECRET' = 48; 'OTP_SECRET' = 48 }

function Convert-EnvLine([string]$line) {
    # Contrasena del usuario sintetico: debe cumplir la politica (mayuscula, minuscula, numero).
    if ($line -match '^DEV_SEED_PASSWORD=') {
        return "DEV_SEED_PASSWORD=Fx$(New-Secret 8)7"
    }
    if ($line -match '^([A-Z0-9_]+)=' -and $secretKeys.ContainsKey($Matches[1])) {
        return "$($Matches[1])=$(New-Secret $secretKeys[$Matches[1]])"
    }
    return $line
}

function Write-Utf8Lf([string]$path, [string[]]$lines) {
    # UTF-8 sin BOM y con LF, para que lo lean bien Docker y Linux.
    $utf8 = New-Object System.Text.UTF8Encoding $false
    [System.IO.File]::WriteAllText($path, (($lines -join "`n") + "`n"), $utf8)
}

function Initialize-EnvFile {
    $envPath = Join-Path $root '.env'
    $example = Get-Content (Join-Path $root '.env.example')
    if (-not (Test-Path $envPath)) {
        Write-Host 'No existe .env: lo creo a partir de .env.example con secretos nuevos.' -ForegroundColor Yellow
        Write-Utf8Lf $envPath ($example | ForEach-Object { Convert-EnvLine $_ })
        return
    }
    # .env existente: agregar solo las variables nuevas, sin tocar las que ya estan.
    $current = @(Get-Content $envPath)
    $existing = @{}
    foreach ($l in $current) { if ($l -match '^([A-Z0-9_]+)=') { $existing[$Matches[1]] = $true } }
    $added = @()
    foreach ($l in $example) {
        if ($l -match '^([A-Z0-9_]+)=' -and -not $existing.ContainsKey($Matches[1])) {
            $added += (Convert-EnvLine $l)
        }
    }
    if ($added.Count -gt 0) {
        $names = ($added | ForEach-Object { ($_ -split '=', 2)[0] }) -join ', '
        Write-Host "Agrego a .env las variables nuevas: $names" -ForegroundColor Yellow
        Write-Utf8Lf $envPath ($current + $added)
    }
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw 'No se encontro docker. Instala Docker Desktop (con WSL2).'
}
if (-not (Test-DockerRunning)) {
    throw 'Docker no esta corriendo. Abri Docker Desktop y espera a que diga "Engine running".'
}

if ($Down -or $Reset) { $ErrorActionPreference = 'Continue' }

if ($Down) {
    & docker @composeArgs down
    exit $LASTEXITCODE
}

if ($Reset) {
    if (-not $Force) {
        $answer = Read-Host 'Esto BORRA la base de datos local (volumen pgdata). Escribi "si" para confirmar'
        if ($answer -ne 'si') { Write-Host 'Cancelado.'; exit 1 }
    }
    & docker @composeArgs down --volumes --remove-orphans
    exit $LASTEXITCODE
}

Initialize-EnvFile

# docker escribe su progreso en stderr: en PowerShell 5.1 no debe cortar el script.
$ErrorActionPreference = 'Continue'
# --renew-anon-volumes: recrea el volumen anonimo de node_modules desde la imagen, asi
# las dependencias nuevas de package.json aparecen sin pasos manuales. La base usa un
# volumen con nombre (pgdata) y no se toca.
$upArgs = @('up', '--build', '--remove-orphans', '--renew-anon-volumes')
if ($Detach) { $upArgs += '--detach'; $upArgs += '--wait' }
& docker @composeArgs @upArgs
$code = $LASTEXITCODE
if ($Detach -and $code -eq 0) {
    Write-Host ''
    Write-Host 'Fluxus levantado:' -ForegroundColor Green
    Write-Host '  Web      http://localhost:5173'
    Write-Host '  API      http://localhost:8000/api/health   (docs: /api/docs)'
    Write-Host '  Mailpit  http://localhost:8025'
}
exit $code
