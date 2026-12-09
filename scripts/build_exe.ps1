#==============================================================================
# scripts/build_exe.ps1 — Construye el ejecutable de Windows de allatu-grabber
#==============================================================================
# Requiere: pyinstaller (se instala automáticamente si falta).
# Genera: dist/Allatu Grabber.exe
#==============================================================================
[CmdletBinding()]
param(
    [switch]$InstallPyInstaller
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path ".").Path
$EntryPoint = Join-Path $ProjectRoot "scripts\entry_gui.py"

Write-Host "== allatu-grabber — build exe ==" -ForegroundColor Cyan

# 0. Comprobar Python
if (!(Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "No se encontró Python en PATH."
    exit 1
}

# 1. Instalar pyinstaller si se pide o falta
if ($InstallPyInstaller -or !(Get-Command pyinstaller -ErrorAction SilentlyContinue)) {
    Write-Host "Instalando PyInstaller ..." -ForegroundColor Yellow
    & python -m pip install pyinstaller --quiet
    if ($LASTEXITCODE -ne 0) {
        Write-Error "No se pudo instalar PyInstaller."
        exit 1
    }
}

# 2. Construir con PyInstaller (un solo archivo .exe)
Write-Host "Construyendo ejecutable onefile ..." -ForegroundColor Yellow
& pyinstaller --onefile --noconsole --name "Allatu Grabber" `
    --add-data "resources;resources" `
    --add-data "src/allatu_grabber;allatu_grabber" `
    --distpath "$ProjectRoot\dist" `
    --workpath "$ProjectRoot\build_onefile" `
    $EntryPoint

if ($LASTEXITCODE -ne 0) {
    Write-Error "PyInstaller falló. Revisa la salida arriba."
    exit 1
}

Write-Host "`n== Listo ==" -ForegroundColor Green
Write-Host "Ejecutable: $ProjectRoot\dist\Allatu Grabber.exe"
Write-Host "Nota: ffmpeg, ffprobe y mp4decrypt deben estar instalados en el PATH del sistema."
Write-Host "Nota: cookies.txt y .wvd son datos de usuario y no van dentro del exe."
