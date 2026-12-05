<#
.SYNOPSIS
    Configura el entorno de desarrollo de allatu-grabber de forma idempotente.

.DESCRIPTION
    Crea el entorno virtual (.venv), instala las dependencias de pyproject.toml
    (incluido el grupo dev), verifica que ffmpeg, ffprobe y mp4decrypt est\u00e9n
    en el PATH e imprime el enlace de descarga de Bento4 cuando falta mp4decrypt.
    Es seguro volver a ejecutarlo cuantas veces se desee.

.NOTES
    Ejecutar en PowerShell: .\scripts\setup.ps1
#>

[CmdletBinding()]
param(
    [string]$VenvDir = ".venv",
    [switch]$NoDeps
)

$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$repoRoot = (Resolve-Path (Join-Path $scriptDir "..")).Path

# Deteccion de Windows valida en PS 5.1 y en PS 7+.
$onWindows = if ($null -ne $env:OS -and $env:OS -eq "Windows_NT") { $true } else { $false }
if (-not $onWindows) { $onWindows = ($PSVersionTable.PSVersion.Major -lt 6) -or $IsWindows }

Write-Host "== allatu-grabber: setup ==" -ForegroundColor Cyan

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "Python no esta en el PATH. Instala Python 3.12+ y reintenta." -ForegroundColor Red
    exit 1
}

$venvPython = if ($onWindows) { Join-Path $VenvDir "Scripts\python.exe" } else { Join-Path $VenvDir "bin/python" }

if (-not (Test-Path $venvPython)) {
    Write-Host "Creando entorno virtual en $VenvDir ..."
    python -m venv $VenvDir
} else {
    Write-Host "El entorno virtual ya existe."
}

if (-not $NoDeps) {
    & $venvPython -m pip install --upgrade pip
    & $venvPython -m pip install -e "$repoRoot[dev]"
}

Write-Host "`nVerificando binarios externos ..."
$binaries = @(
    @{ Name = "ffmpeg";     Fix = "winget install -e --id Gyan.FFmpeg" },
    @{ Name = "ffprobe";    Fix = "winget install -e --id Gyan.FFmpeg" },
    @{ Name = "mp4decrypt"; Fix = "winget install -e --id AxiomaticSystems.Bento4" }
)

$missing = @()
foreach ($binary in $binaries) {
    if (Get-Command $binary.Name -ErrorAction SilentlyContinue) {
        Write-Host "  [OK] $($binary.Name)" -ForegroundColor Green
    } else {
        Write-Host "  [FALTA] $($binary.Name) -> $($binary.Fix)" -ForegroundColor Yellow
        $missing += $binary.Name
    }
}

if ($missing -contains "mp4decrypt") {
    Write-Host "`nmp4decrypt viene en Bento4: https://www.bento4.com/downloads/" -ForegroundColor Cyan
}
if ($missing.Count -gt 0) {
    Write-Host "`nFaltan binarios. Instalalos antes de descargar." -ForegroundColor Yellow
    exit 1
}

Write-Host "`nEntorno listo. Activa con:" -ForegroundColor Cyan
if ($onWindows) { Write-Host "  .\$VenvDir\Scripts\Activate.ps1" } else { Write-Host "  source $VenvDir/bin/activate" }
Write-Host "Luego: allatu --selftest"
