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
    # Directorio del entorno virtual.
    [string]$VenvDir = ".venv",

    # No instalar dependencias (solo crear el venv y verificar binarios).
    [switch]$NoDeps
)

$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$repoRoot = Resolve-Path (Join-Path $scriptDir "..")

Write-Host "== allatu-grabber: setup del entorno ==" -ForegroundColor Cyan

# ------------------------------------------------------------------ 1. venv
if (-not (Test-Path (Join-Path $VenvDir "Scripts" "Activate.ps1"))) {
    Write-Host "Creando entorno virtual en $VenvDir ..."
    python -m venv $VenvDir
} else {
    Write-Host "Entorno virtual ya presente en $VenvDir."
}

# Ruta del pip/python del venv.
if ($IsWindows) {
    $venvPython = Join-Path $VenvDir "Scripts" "python.exe"
    $venvPip = Join-Path $VenvDir "Scripts" "pip.exe"
    $activate = Join-Path $VenvDir "Scripts" "Activate.ps1"
} else {
    $venvPython = Join-Path $VenvDir "bin" "python"
    $venvPip = Join-Path $VenvDir "bin" "pip"
    $activate = Join-Path $VenvDir "bin" "activate"
}

# ------------------------------------------------------------------ 2. dependencias
if (-not $NoDeps) {
    Write-Host "Actualizando pip e instalando dependencias (esto puede tardar) ..."
    & $venvPython -m pip install --upgrade pip
    & $venvPip install -e "$repoRoot[dev]"
}

# ------------------------------------------------------------------ 3. binarios externos
Write-Host "`nVerificando binarios externos en el PATH ..."
$binaries = @(
    @{ Name = "ffmpeg";   Fix = "winget install ffmpeg" },
    @{ Name = "ffprobe";  Fix = "winget install ffmpeg" },
    @{ Name = "mp4decrypt"; Fix = "winget install -e --id AxiomaticSystems.Bento4" },
)

$missing = @()
foreach ($b in $binaries) {
    $cmd = Get-Command $b.Name -ErrorAction SilentlyContinue
    if ($cmd) {
        $version = ""
        try {
            $version = ($cmd | Select-Object -First 1).Version
        } catch {}
        Write-Host "  [OK] $($b.Name)  ($version)" -ForegroundColor Green
    } else {
        Write-Host "  [FALTA] $($b.Name)  ->  $($b.Fix)" -ForegroundColor Yellow
        $missing += $b.Name
    }
}

if ($missing -contains "mp4decrypt") {
    Write-Host "`nmp4decrypt viene incluido en Bento4 (Axiomatic Systems)." -ForegroundColor Cyan
    Write-Host "  Descarga directa: https://www.bento4.com/downloads/" -ForegroundColor Cyan
    Write-Host "  O v\u00eda winget:   winget install -e --id AxiomaticSystems.Bento4" -ForegroundColor Cyan
}

if ($missing.Count -gt 0) {
    Write-Host "`nAlgunos binarios est\u00e1n faltando. Instalalos antes de usar `grab`." -ForegroundColor Yellow
} else {
    Write-Host "`nTodos los binarios est\u00e1n disponibles." -ForegroundColor Green
}

# ------------------------------------------------------------------ 4. fin
Write-Host "`nPara activar el entorno:" -ForegroundColor Cyan
if ($IsWindows) {
    Write-Host "  .\$VenvDir\Scripts\Activate.ps1"
} else {
    Write-Host "  source $VenvDir/bin/activate"
}
Write-Host "Luego: python -m allatu_grabber --help  o  allatu --help" -ForegroundColor Cyan
