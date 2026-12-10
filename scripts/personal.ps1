<#
.SYNOPSIS
    Maneja tu Fluxus privado: el de uso real, en esta PC (ADR-0021).
.DESCRIPTION
    Corre en el proyecto "fluxus-personal", separado del entorno de desarrollo. Solo se ve
    desde esta PC (127.0.0.1) y, con Tailscale, desde tus dispositivos. Guia: docs/uso-personal.md.
.EXAMPLE
    ./scripts/personal.ps1 instalar            # la primera vez
    ./scripts/personal.ps1 estado
    ./scripts/personal.ps1 encender            # o apagar (los datos no se borran)
    ./scripts/personal.ps1 actualizar          # backup + version nueva; si falla, vuelve atras
    ./scripts/personal.ps1 cerrar-registro     # o abrir-registro
    ./scripts/personal.ps1 celular             # lo conecta con Tailscale
    ./scripts/personal.ps1 backup
    ./scripts/personal.ps1 probar-backup       # comprueba que el ultimo backup se puede leer
    ./scripts/personal.ps1 restaurar -Archivo fluxus-AAAAMMDDTHHMMSSZ.dump.age
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet('instalar', 'estado', 'encender', 'apagar', 'actualizar', 'abrir-registro',
        'cerrar-registro', 'celular', 'backup', 'probar-backup', 'restaurar')]
    [string]$Accion,
    [string]$Archivo,
    # Carpeta de la clave y de la copia de los backups
    [string]$Carpeta = (Join-Path $env:USERPROFILE 'Fluxus'),
    # Archivo con la clave privada de los backups (si la moviste de la carpeta)
    [string]$Clave,
    # Solo para ensayos: otro nombre de proyecto y otros puertos
    [string]$Proyecto = 'fluxus-personal',
    [int]$PuertoWeb = 8090,
    [int]$PuertoCorreo = 8091,
    [string]$Tag
)

$ErrorActionPreference = 'Stop'
# Sin BOM al pasarle texto a docker (arruinaria la clave de los backups).
$OutputEncoding = New-Object System.Text.ASCIIEncoding
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not $Clave) { $Clave = Join-Path $Carpeta 'clave-backups.txt' }
$sufijo = $Proyecto -replace '^fluxus-', ''
$envFile = ".env.$sufijo"
$estado = Join-Path $root ".despliegue-$sufijo"
$dc = @('compose', '-p', $Proyecto, '--env-file', $envFile,
    '-f', 'compose.yml', '-f', 'compose.prod.yml', '-f', 'compose.personal.yml')

# ---------------------------------------------------------------- utilidades
function Stop-ConError([string]$mensaje) {
    Write-Host "ERROR: $mensaje" -ForegroundColor Red
    exit 1
}

function Invoke-Dc([string[]]$argumentos) {
    & docker @dc @argumentos | Out-Host
    return ($LASTEXITCODE -eq 0)
}

function New-Secret([int]$Bytes) {
    $buffer = New-Object byte[] $Bytes
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($buffer)
    $rng.Dispose()
    return -join ($buffer | ForEach-Object { $_.ToString('x2') })
}

function Write-Utf8Lf([string]$ruta, [string[]]$lineas) {
    $utf8 = New-Object System.Text.UTF8Encoding $false
    [System.IO.File]::WriteAllText($ruta, (($lineas -join "`n") + "`n"), $utf8)
}

function Get-EnvValor([string]$nombre) {
    foreach ($l in [System.IO.File]::ReadAllLines((Join-Path $root $envFile))) {
        if ($l.StartsWith("$nombre=")) { return $l.Substring($nombre.Length + 1) }
    }
    return ''
}

function Set-EnvValores([hashtable]$valores, [string[]]$lineas) {
    $vistos = @{}
    $salida = foreach ($l in $lineas) {
        if ($l -match '^([A-Z0-9_]+)=' -and $valores.ContainsKey($Matches[1])) {
            $vistos[$Matches[1]] = $true
            "$($Matches[1])=$($valores[$Matches[1]])"
        }
        else { $l }
    }
    $salida = @($salida)
    foreach ($k in $valores.Keys) { if (-not $vistos[$k]) { $salida += "$k=$($valores[$k])" } }
    Write-Utf8Lf (Join-Path $root $envFile) $salida
}

function Update-EnvValores([hashtable]$valores) {
    Set-EnvValores $valores ([System.IO.File]::ReadAllLines((Join-Path $root $envFile)))
}

function Use-Version([string]$version) { $env:FLUXUS_TAG = $version }

function Get-VersionActual {
    if (Test-Path $estado) { return (Get-Content $estado -TotalCount 1).Trim() }
    return ''
}

function Start-Fluxus {
    # Levanta y controla de punta a punta que responda, y que sea la version esperada.
    if (-not (Invoke-Dc @('--progress', 'quiet', 'up', '-d', '--no-build', '--wait', '--wait-timeout', '300', '--remove-orphans'))) { return $false }
    for ($i = 0; $i -lt 12; $i++) {
        try {
            $s = Invoke-RestMethod -Uri "http://127.0.0.1:$(Get-EnvValor 'PUERTO_WEB')/api/health" -TimeoutSec 5
            if ($s.status -eq 'ok' -and $s.version -eq $env:FLUXUS_TAG) { return $true }
        }
        catch { Write-Verbose "todavia no responde" }
        Start-Sleep -Seconds 3
    }
    Write-Host 'La app no responde como deberia.' -ForegroundColor Yellow
    return $false
}

function Build-Version([string]$version) {
    Use-Version $version
    Write-Host "== Construyendo la version $version (puede tardar unos minutos)"
    if (-not (Invoke-Dc @('--progress', 'quiet', 'build', 'api', 'web', 'backup'))) { Stop-ConError 'no se pudo construir.' }
}

function New-NombreVersion {
    if ($Tag) { return $Tag }
    $sha = & git rev-parse --short HEAD
    return "$(Get-Date -Format 'yyyyMMdd-HHmmss')-$sha"
}

function Remove-ImagenesViejas([string[]]$conservar) {
    foreach ($img in @(& docker images --format '{{.Repository}}:{{.Tag}}')) {
        if ($img -match '^fluxus/(backend|web|backup):(\d{8}-\d{6}-[0-9a-f]+)$' -and $conservar -notcontains $Matches[2]) {
            & docker image rm $img | Out-Null
        }
    }
}

function Invoke-Backup { return (Invoke-Dc @('exec', '-T', 'backup', 'backup.sh', 'una-vez')) }

function Assert-Instalado {
    if (-not (Test-Path (Join-Path $root $envFile)) -or -not (Get-VersionActual)) {
        Stop-ConError 'todavia no esta instalado: ./scripts/personal.ps1 instalar'
    }
    Use-Version (Get-VersionActual)
}

function Invoke-RestaurarAparte([string]$nombre) {
    if (-not (Test-Path $Clave)) { Stop-ConError "no encuentro la clave privada en $Clave (usa -Clave)" }
    Write-Host "== Restaurando $nombre en una base aparte"
    [System.IO.File]::ReadAllText($Clave) | & docker @dc exec -T backup backup.sh restaurar $nombre | Out-Host
    if ($LASTEXITCODE -ne 0) { Stop-ConError 'no se pudo restaurar. Tu Fluxus sigue como estaba.' }
}

function Get-Tailscale {
    $c = Get-Command tailscale -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    $fijo = Join-Path $env:ProgramFiles 'Tailscale\tailscale.exe'
    if (Test-Path $fijo) { return $fijo }
    Stop-ConError 'Tailscale no esta instalado: https://tailscale.com/download'
}

# ---------------------------------------------------------------- acciones
# Las variables se devuelven al salir (finally): si quedaran en la consola, dev.ps1 usaria
# por error la configuracion de tu Fluxus privado.
$previas = @{ FLUXUS_ENV_FILE = $env:FLUXUS_ENV_FILE; FLUXUS_TAG = $env:FLUXUS_TAG }
try {
$env:FLUXUS_ENV_FILE = $envFile
$null = & docker version --format '{{.Server.Version}}'
if ($LASTEXITCODE -ne 0) { Stop-ConError 'Docker no esta corriendo. Abri Docker Desktop y proba de nuevo.' }

switch ($Accion) {
    'instalar' {
        if (Get-VersionActual) { Stop-ConError 'ya esta instalado. Para una version nueva: actualizar.' }
        $copia = Join-Path $Carpeta 'backups'
        New-Item -ItemType Directory -Force $copia | Out-Null

        if (-not (Test-Path (Join-Path $root $envFile))) {
            # Si el volumen ya tiene datos, una clave nueva no serviria para abrirlos.
            $vol = & docker volume ls -q --filter "name=^$Proyecto-datos$"
            if ($vol) { Stop-ConError "hay datos en el volumen $Proyecto-datos pero falta $envFile." }
            & docker build -q -t fluxus/backup:clave infra/backup | Out-Null
            if (-not (Test-Path $Clave)) {
                $par = & docker run --rm --entrypoint age-keygen fluxus/backup:clave
                if ($LASTEXITCODE -ne 0) { Stop-ConError 'no se pudo crear la clave de los backups.' }
                Write-Utf8Lf $Clave $par
            }
            & docker image rm fluxus/backup:clave | Out-Null
            $publica = ([regex]'age1[a-z0-9]+').Match([System.IO.File]::ReadAllText($Clave)).Value
            if (-not $publica) { Stop-ConError "la clave de $Clave no es valida." }
            $plantilla = [System.IO.File]::ReadAllLines((Join-Path $root '.env.produccion.example'))
            Set-EnvValores @{
                APP_ENV = 'personal'; FLUXUS_REGISTRY = 'fluxus'; DOMINIO = ''
                APP_PUBLIC_URL = "http://localhost:$PuertoWeb"
                POSTGRES_PASSWORD = (New-Secret 24); JWT_SECRET = (New-Secret 48); OTP_SECRET = (New-Secret 48)
                REGISTRO_ABIERTO = 'true'
                SMTP_HOST = 'mailpit'; SMTP_PORT = '1025'; SMTP_USER = ''; SMTP_PASSWORD = ''
                SMTP_FROM = 'Fluxus <no-reply@fluxus.local>'; SMTP_STARTTLS = 'false'
                BACKUP_CLAVE_PUBLICA = $publica; BACKUP_REMOTO = ''
                BACKUP_S3_ENDPOINT = ''; BACKUP_S3_REGION = ''; BACKUP_S3_ACCESS_KEY = ''; BACKUP_S3_SECRET_KEY = ''
                MONITOR_EMAIL = 'aviso@fluxus.local'
                CARPETA_BACKUPS = ($copia -replace '\\', '/')
                FLUXUS_PROYECTO = $Proyecto; PUERTO_WEB = "$PuertoWeb"; PUERTO_CORREO = "$PuertoCorreo"
            } $plantilla
        }
        & docker volume create "$Proyecto-datos" | Out-Null
        & docker volume create "$Proyecto-backups" | Out-Null
        $nueva = New-NombreVersion
        Build-Version $nueva
        if (-not (Start-Fluxus)) { Stop-ConError "no arranco. Detalle: docker compose -p $Proyecto logs" }
        Set-Content -Path $estado -Value $nueva -Encoding ascii
        Write-Host ''
        Write-Host "Listo. Tu Fluxus: http://localhost:$(Get-EnvValor 'PUERTO_WEB')" -ForegroundColor Green
        Write-Host "Buzon (codigos de ingreso): http://localhost:$(Get-EnvValor 'PUERTO_CORREO')"
        Write-Host "IMPORTANTE: guarda una copia de $Clave fuera de esta PC. Sin ella los backups no sirven." -ForegroundColor Yellow
    }
    'estado' {
        Assert-Instalado
        Write-Host "Version: $(Get-VersionActual) | Registro abierto: $(Get-EnvValor 'REGISTRO_ABIERTO') | Direccion: $(Get-EnvValor 'APP_PUBLIC_URL')"
        $null = Invoke-Dc @('ps', '--format', 'table {{.Service}}\t{{.Status}}')
        $ultimo = Get-ChildItem (Get-EnvValor 'CARPETA_BACKUPS') -Filter 'fluxus-*.dump.age' | Sort-Object Name | Select-Object -Last 1
        if ($ultimo) { Write-Host "Ultimo backup: $($ultimo.Name)" } else { Write-Host 'Todavia no hay backups.' -ForegroundColor Yellow }
    }
    'encender' {
        Assert-Instalado
        if (-not (Start-Fluxus)) { Stop-ConError 'no arranco.' }
        Write-Host 'Encendido.' -ForegroundColor Green
    }
    'apagar' {
        Assert-Instalado
        if (-not (Invoke-Dc @('--progress', 'quiet', 'stop'))) { Stop-ConError 'no se pudo apagar.' }
        Write-Host 'Apagado. Los datos siguen guardados.' -ForegroundColor Green
    }
    'actualizar' {
        Assert-Instalado
        $anterior = Get-VersionActual
        Write-Host '== Backup previo'
        if (-not (Invoke-Backup)) { Stop-ConError 'fallo el backup: no se actualiza.' }
        $nueva = New-NombreVersion
        if (-not $Tag) { Build-Version $nueva } else { Use-Version $nueva }
        if (Start-Fluxus) {
            Set-Content -Path $estado -Value $nueva -Encoding ascii
            Remove-ImagenesViejas @($nueva, $anterior)
            Write-Host "Actualizado a $nueva." -ForegroundColor Green
        }
        else {
            Write-Host "== La version nueva fallo: se vuelve a $anterior" -ForegroundColor Yellow
            Use-Version $anterior
            if (Start-Fluxus) { Stop-ConError "no se actualizo; sigue funcionando la version $anterior." }
            Stop-ConError "tampoco arranco la version $anterior."
        }
    }
    { $_ -in 'abrir-registro', 'cerrar-registro' } {
        Assert-Instalado
        $abierto = if ($Accion -eq 'abrir-registro') { 'true' } else { 'false' }
        Update-EnvValores @{ REGISTRO_ABIERTO = $abierto }
        if (-not (Start-Fluxus)) { Stop-ConError 'no arranco.' }
        Write-Host "Registro abierto: $abierto" -ForegroundColor Green
    }
    'celular' {
        Assert-Instalado
        if ((Get-EnvValor 'REGISTRO_ABIERTO') -ne 'false') { Stop-ConError 'primero crea tu cuenta y corre: ./scripts/personal.ps1 cerrar-registro' }
        $ts = Get-Tailscale
        $info = & $ts status --json | Out-String | ConvertFrom-Json
        if ($info.BackendState -ne 'Running') { Stop-ConError 'Tailscale no esta conectado: abrilo e inicia sesion.' }
        $nombre = $info.Self.DNSName.TrimEnd('.')
        # "serve" publica SOLO dentro de tu red de Tailscale ("funnel" seria a internet: no se usa).
        & $ts serve --bg --https=443 "http://127.0.0.1:$(Get-EnvValor 'PUERTO_WEB')" | Out-Host
        if ($LASTEXITCODE -ne 0) { Stop-ConError 'Tailscale no pudo publicar la app (mira el mensaje de arriba).' }
        & $ts serve --bg --https=8443 "http://127.0.0.1:$(Get-EnvValor 'PUERTO_CORREO')" | Out-Host
        if ($LASTEXITCODE -ne 0) { Stop-ConError 'Tailscale no pudo publicar el buzon.' }
        Update-EnvValores @{ APP_PUBLIC_URL = "https://$nombre" }
        if (-not (Start-Fluxus)) { Stop-ConError 'no arranco.' }
        Write-Host "En el celular, con Tailscale conectado:" -ForegroundColor Green
        Write-Host "  Fluxus: https://$nombre"
        Write-Host "  Buzon:  https://${nombre}:8443"
    }
    'backup' {
        Assert-Instalado
        if (-not (Invoke-Backup)) { Stop-ConError 'fallo el backup.' }
        Write-Host "Copia cifrada en $(Get-EnvValor 'CARPETA_BACKUPS')" -ForegroundColor Green
    }
    { $_ -in 'probar-backup', 'restaurar' } {
        Assert-Instalado
        $copia = Get-EnvValor 'CARPETA_BACKUPS'
        if (-not $Archivo) {
            if ($Accion -eq 'restaurar') { Stop-ConError "indica -Archivo (estan en $copia)." }
            $Archivo = (Get-ChildItem $copia -Filter 'fluxus-*.dump.age' | Sort-Object Name | Select-Object -Last 1).Name
        }
        $nombre = Split-Path -Leaf $Archivo
        if ($nombre -notmatch '^fluxus-\d{8}T\d{6}Z\.dump\.age$') { Stop-ConError "no es un backup de Fluxus: $nombre" }
        # Se usa el de la carpeta de Windows: es el que queda si se pierde Docker.
        $null = Invoke-Dc @('exec', '-T', 'backup', 'cp', "/copia/$nombre", "/backups/$nombre")
        Invoke-RestaurarAparte $nombre
        if ($Accion -eq 'probar-backup') {
            $null = Invoke-Dc @('exec', '-T', 'backup', 'dropdb', '--force', 'fluxus_restauracion')
            Write-Host 'El backup se puede restaurar. No se cambio nada.' -ForegroundColor Green
        }
        else {
            $null = Invoke-Dc @('exec', '-T', 'backup', 'backup.sh', 'bajas')
            $bajas = @(& docker @dc exec -T backup backup.sh ids-bajas)
            if (-not (Invoke-Dc @('--progress', 'quiet', 'stop', 'web', 'worker', 'api'))) { Stop-ConError 'no se pudo detener la app.' }
            $vieja = & docker @dc exec -T backup backup.sh reemplazar
            if ($LASTEXITCODE -ne 0) { $null = Start-Fluxus; Stop-ConError 'no se pudo cambiar la base.' }
            if (-not (Invoke-Dc @('--progress', 'quiet', 'up', '-d', '--no-build', '--no-deps', '--wait', 'api'))) { Stop-ConError 'la app no arranco.' }
            ($bajas -join "`n") | & docker @dc exec -T api python -m app.scripts.aplicar_bajas | Out-Host
            if (-not (Start-Fluxus)) { Stop-ConError 'no arranco.' }
            Write-Host "Restaurado. La base anterior quedo guardada como $vieja." -ForegroundColor Green
        }
    }
}
}
finally {
    foreach ($k in $previas.Keys) { [Environment]::SetEnvironmentVariable($k, $previas[$k]) }
}
