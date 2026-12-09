#==============================================================================
# scripts/setup.ps1 — Instalador de desarrollo para allatu-grabber (Windows)
#==============================================================================
# Crea el venv, instala dependencias, verifica ffmpeg/ffprobe/mp4decrypt en
# PATH e imparte el enlace de descarga de Bento4 cuando falta mp4decrypt.
# Idempotente: seguro volver a ejecutarlo.
#==============================================================================
[CmdletBinding()]
param(
    [string]$Python = "python",
    [string]$VenvDir = ".venv",
    [string]$ProjectRoot = (Resolve-Path ".").Path
)

$ErrorActionPreference = "Stop"
$PSDefaultParameterValues['*:ErrorAction'] = 'Stop'

Write-Host "== allatu-grabber setup ==" -ForegroundColor Cyan

#------------------------------------------------------------------------------
# 0. Comprobar Python
#------------------------------------------------------------------------------
if (!(Get-Command $Python -ErrorAction SilentlyContinue)) {
    Write-Error "No se encontró Python ($Python). Instala Python 3.12+ y reintenta."
    exit 1
}
$pyVersion = & $Python --version 2>&1
Write-Host "Python detectado: $pyVersion" -ForegroundColor Green

#------------------------------------------------------------------------------
# 1. Crear venv si no existe
#------------------------------------------------------------------------------
$VenvPath = Join-Path $ProjectRoot $VenvDir
if (!(Test-Path $VenvPath)) {
    Write-Host "Creando entorno virtual en $VenvPath ..." -ForegroundColor Yellow
    & $Python -m venv $VenvPath
    if ($LASTEXITCODE -ne 0) { Write-Error "No se pudo crear el venv."; exit 1 }
} else {
    Write-Host "Entorno virtual ya existe: $VenvPath" -ForegroundColor Green
}

#------------------------------------------------------------------------------
# 2. Rutas del venv
#------------------------------------------------------------------------------
$VenvPython = Join-Path $VenvPath "Scripts\python.exe"
$VenvPip    = Join-Path $VenvPath "Scripts\pip.exe"
$VenvActivate = Join-Path $VenvPath "Scripts\Activate.ps1"

#------------------------------------------------------------------------------
# 3. Actualizar pip dentro del venv
#------------------------------------------------------------------------------
Write-Host "Actualizando pip ..." -ForegroundColor Yellow
& $VenvPython -m pip install --upgrade pip --quiet
if ($LASTEXITCODE -ne 0) { Write-Error "Fallo al actualizar pip."; exit 1 }

#------------------------------------------------------------------------------
# 4. Instalar dependencias del proyecto (con marcadores de plataforma)
#------------------------------------------------------------------------------
$PyProject = Join-Path $ProjectRoot "pyproject.toml"
if (!(Test-Path $PyProject)) {
    Write-Error "No se encontró pyproject.toml en $ProjectRoot."
    exit 1
}

Write-Host "Instalando dependencias desde pyproject.toml ..." -ForegroundColor Yellow
& $VenvPip install -e "$ProjectRoot[dev,gui]" --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Error "Fallo al instalar dependencias. Revisa la salida de pip."
    exit 1
}
Write-Host "Dependencias instaladas." -ForegroundColor Green

#------------------------------------------------------------------------------
# 5. Verificar binarios externos en PATH
#------------------------------------------------------------------------------
function Test-Binary($name) {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if ($cmd) {
        $ver = & $name --version 2>&1 | Select-Object -First 1
        Write-Host "  [OK] $name : $ver" -ForegroundColor Green
        return $true
    }
    Write-Host "  [FALTA] $name no está en PATH." -ForegroundColor Red
    return $false
}

Write-Host "Verificando binarios externos ..." -ForegroundColor Yellow
$ffmpegOk   = Test-Binary "ffmpeg"
$ffprobeOk  = Test-Binary "ffprobe"
$mp4decryptOk = Test-Binary "mp4decrypt"

$allBinariesOk = $ffmpegOk -and $ffprobeOk -and $mp4decryptOk

#------------------------------------------------------------------------------
# 6. Cuando falta mp4decrypt, indicar enlace de Bento4
#------------------------------------------------------------------------------
if (-not $mp4decryptOk) {
    Write-Host @"

mp4decrypt pertenece al paquete Bento4.
Descarga Bento4 (Windows):
  https://www.bento4.com/downloads/
Busca el ZIP de Bento4 para Windows, descompríalo y añade la carpeta `bin`
 al PATH del sistema (o reinstala con `winget install Bento4.Bento4`).

"@ -ForegroundColor Yellow
}

#------------------------------------------------------------------------------
# 7. Resumen
#------------------------------------------------------------------------------
Write-Host "`n== Resumen ==" -ForegroundColor Cyan
Write-Host "  Venv: $VenvPath"
Write-Host "  Activar: `& '$VenvActivate'"
Write-Host "  Ejecutar CLI:  allatu-grabber --help"
Write-Host "  Ejecutar GUI:  allatu-grabber-gui"
if ($allBinariesOk) {
    Write-Host "  Binarios externos: todos presentes." -ForegroundColor Green
} else {
    Write-Host "  Binarios externos: FALTAN algunos (ver arriba)." -ForegroundColor Red
}

if (-not $allBinariesOk) {
    Write-Host "`nInstala los binarios faltantes y vuelve a ejecutar este script." -ForegroundColor Yellow
    exit 0
}
exit 0
