# allatu-grabber

Núcleo headless + interfaz PySide6 para grabar episodios **Widevine** de ¡Allá tu! (Mediaset Infinity / Telecinco), con vigilancia del listado para un concursante concreto.

## Uso rápido

### CLI
```powershell
# Crear el venv, instalar dependencias y verificar binarios externos
.\scripts\setup.ps1

# Verificar el entorno (ffmpeg / ffprobe / mp4decrypt en PATH, .wvd, cookies)
python -m allatu_grabber preflight
python -m allatu_grabber --selftest

# Descargar un episodio
python -m allatu_grabber grab <url>

# Vigilar el listado del programa (uso puntual o persistente)
python -m allatu_grabber watch --once
python -m allatu_grabber watch

# Importar cookies Netscape
python -m allatu_grabber cookies <ruta\cookies.txt>

# Reiniciar el estado de episodios vistos
python -m allatu_grabber state reset
```

### Interfaz gráfica
```powershell
allatu-gui          # o: python -m allatu_grabber.ui.app
```

## Requisitos

- **Python 3.12+** (probado en 3.13)
- **Binarios externos en el PATH**: `ffmpeg`, `ffprobe`, `mp4decrypt` (mp4decrypt viene en **Bento4**)
  - `winget install ffmpeg`
  - `winget install -e --id AxiomaticSystems.Bento4`  ·  descarga: https://www.bento4.com/downloads/
- **Widevine**: un `.wvd` legible (por defecto `%LOCALAPPDATA%\allatu-grabber\device.wvd`)
- **Cookies**: un `cookies.txt` en formato Netscape con una sesión válida (por defecto `%LOCALAPPDATA%\allatu-grabber\cookies.txt`)

## Configuración

`%LOCALAPPDATA%\allatu-grabber\config.json` (todos los campos son opcionales):

```json
{
  "output_dir": "C:\\Videos\\AllaTu",
  "cookies_path": "C:\\Users\\tu\\Desktop\\cookies.txt",
  "wvd_path": "C:\\Users\\tu\\AppData\\Local\\allatu-grabber\\device.wvd",
  "keyword": "Marc",
  "locations": ["Lleida", "Lérida"],
  "poll_interval_seconds": 300,
  "active_hours_start": 8,
  "active_hours_end": 23,
  "auto_download": false,
  "retention_days": 30
}
```

## Calidad / paquete

```powershell
ruff check src
python -m mypy --strict src
pytest
```

## Aviso de uso personal

Esta herramienta se proporciona **solo para uso personal y archivo privado**. Respeta los Términos de Servicio de Mediaset Infinity / Telecinco y la normativa sobre derechos de autor aplicable. No redistribuyas material descargado. El objetivo es vigilar el listado de ¡Allá tu! por menciones de **Marc + Lleida/Lérida** para un uso doméstico y privado.
