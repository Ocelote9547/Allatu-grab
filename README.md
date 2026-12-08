# allatu-grabber

Herramienta para Windows que descarga episodios protegidos con Widevine de
**"¡Allá tú!"** (Mediaset Infinity / Telecinco) y vigila el listado de episodios
buscando a un concursante concreto.

## Estructura del proyecto

```
allatu-grabber/
├── allatu                      # lanzador sin empaquetar: allatu <cmd> | allatu --gui
├── pyproject.toml              # dependencias exactas, ruff, mypy, puntos de entrada
├── scripts/
│   └── setup.ps1               # instalador de desarrollo (Windows, venv)
├── docs/
│   └── ARCHITECTURE.md         # mapa de módulos y flujo de datos
├── resources/
│   ├── theme.qss               # tema oscuro único (QSS)
│   └── icons/                  # iconos SVG
├── src/
│   └── allatu_grabber/         # núcleo headless (sin GUI) + capa Qt
│       ├── config.py           # pydantic-settings desde config.json
│       ├── state.py            # estado JSON atomico (seen GUIDs, newest, last_poll)
│       ├── env.py              # preflight (nunca lanza, hallazgos tipados)
│       ├── net.py              # httpx.Client factory + cookies Netscape
│       ├── mediaset.py         # adaptador de endpoints (incertidumbre aislada)
│       ├── listing.py          # listado paginado y episodios normalizados
│       ├── match.py            # match sobre descripcion (NFKD, score 2/1/0)
│       ├── grab.py             # maquina de estados de descarga
│       ├── watcher.py          # vigilancia con APScheduler y eventos tipados
│       ├── notify.py           # toast winotify + webhook
│       ├── logging_setup.py    # structlog consola + archivo rotativo
│       ├── cli.py              # argparse: preflight/grab/watch/cookies/state
│       ├── __main__.py         # python -m allatu_grabber
│       └── qt/                 # capa PySide6 (ventana, vistas, workers, toasts)
└── tests/                      # suite pytest (HTTP mockeado)
```

## Requisitos

- Python 3.12+
- Binarios externos en `PATH`: `ffmpeg`, `ffprobe`, `mp4decrypt`
- (Windows) Dispositivo Widevine `.wvd` y cookies de sesión de mediasetinfinity.es

## Instalación (Windows)

```powershell
# 1. Clonar el repositorio
git clone <repo> allatu-grabber
cd allatu-grabber

# 2. Ejecutar el instalador (crea .venv, instala dependencias, verifica binarios)
.\scripts\setup.ps1

# 3. Activar el entorno
.\.venv\Scripts\Activate.ps1
```

`setup.ps1` es idempotente: seguro volver a ejecutarlo. Si falta `mp4decrypt`, el
script imprime el enlace de descarga de **Bento4** (https://www.bento4.com/downloads/)
o el comando `winget install Bento4.Bento4`.

## Primera ejecución

```powershell
# Comprobar entorno (debe salir con código 0)
allatu-grabber preflight

# Autotest: preflight + lectura en seco del listado (sin descargar)
allatu-grabber preflight --selftest

# Descargar un episodio por su URL de reproductor
allatu-grabber grab "https://www.mediasetinfinity.es/programas-tv/alla-tu/2026/episodios/programa-282-40_020825705/player/"

# Lanzar la interfaz grafica
allatu-grabber-gui
# o
allatu --gui
```

La interfaz tiene tres vistas: **Descargas** (URL, carpeta, calidad, avance y cancelar),
**Vigilancia** (concursante Marc + Lleida, intervalo, horario activo, activar/detener,
coincidencias de la sesión) y **Ajustes** (cookies, .wvd, plantilla, retención, webhook,
bandeja).

## Importar cookies

1. En el navegador, instala una extensión exportadora de cookies (formato Netscape
   `cookies.txt`) y exporta las cookies de `mediasetinfinity.es`.
2. En la app, ve a **Ajustes > Cookies de sesión > Importar cookies** y selecciona el
   archivo. La app valida que tenga formato Netscape y lo guarda en el directorio de
   configuración.
3. Equivalente CLI: `allatu-grabber cookies <ruta\cookies.txt>`.

## Dispositivo Widevine (.wvd)

El módulo de descifrado Widevine necesita un dispositivo `.wvd`. Coloca el archivo en
cualquier ruta y configúralo en **Ajustes > Dispositivo Widevine (.wvd)** o mediante
`wvd_path` en `config.json`. Sin `.wvd` los episodios DRM no se podrán descifrar
(clave `invalid_key`).

## Vigilancia con el Programador de tareas de Windows

Para vigilar periódicamente sin tener la app abierta, crea una tarea que ejecute la
lectura en seco:

```powershell
# Ejemplo: un poll cada 5 minutos
$action = New-ScheduledTaskAction -Execute "allatu-grabber" -Argument "watch --once"
$trigger = New-ScheduledTaskTrigger -Once -At 08:00 -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration (New-TimeSpan -Hours 14)
Register-ScheduledTask -TaskName "Allatu Watcher" -Action $action -Trigger $trigger -RunLevel Highest
```

En la UI, marca **"Descargar automáticamente al hacer coincidencia"** si quieres que la
app descargue el episodio nada más detectar a Marc + Lleida. De lo contrario solo se
registra la coincidencia y se muestra un toast.

## Solución de problemas

| Síntoma | Posible causa | Qué hacer |
|---------|---------------|-----------|
| `preflight` falla con `!! binary_ffmpeg` / `ffprobe` / `mp4decrypt` | Falta un binario en `PATH` | Instálalo (el mensaje muestra el comando `winget` exacto) |
| `geob_block` | Episodio no disponible en tu región | Usa una VPN o verifica disponibilidad en España |
| `session_expired` | Cookies caducadas o ausentes | Vuelve a exportar `cookies.txt` e impórtalas |
| `invalid_key` | Clave Widevine no obtenida / `.wvd` inválido | Revisa la ruta del `.wvd` y la URL de licencia |
| `manifest_change` | El manifiesto del video cambió | El adaptador `mediaset.py` necesita revisarse (marcado `VERIFICAR EN VIVO`) |
| `disk` | Menos de 2 GB libres | Libera espacio en la carpeta de salida |
| No hay coincidencias | Fuera del horario activo o sin coincidencias | Revisa horario activo y el listado |

## Uso personal

Esta herramienta está destinada al **uso personal y privado** para descargar episodios
a los que el usuario ya tiene acceso a través de Mediaset Infinity. Respeta los
términos de servicio de la plataforma y los derechos de autor. No distribuyas contenido
descargado.

## Desarrollo

```powershell
# Ejecutar pruebas
pytest

# Linter y analizador de tipos
ruff check
mypy
```

## Licencia

MIT. Véase `LICENSE`.
