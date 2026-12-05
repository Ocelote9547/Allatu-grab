# Arquitectura — allatu_grabber

Una página. Ver `src/allatu_grabber/`.

## Mapa de módulos

### Núcleo headless (sin GUI, síncrono)
- `config.py` — `Settings` (pydantic-settings) desde `%LOCALAPPDATA%\allatu-grabber\config.json`; `config_dir`, `config_path`, `state_path`, `cookies_path`, `wvd_path`.
- `mediaset.py` — adaptador único de endpoints/patrones de Mediaset Infinity; documenta lo que hay que verificar en vivo. Nadie más inventa URLs.
- `net.py` — `build_client` (httpx, timeouts, UA, jar Netscape); `load_netscape_cookies`.
- `listing.py` — `fetch_episodes`; `Episode`; parsea JSON embebido (`__NEXT_DATA__`, ld+json…).
- `match.py` — `normalize` (NFKD, sin tildes, minúsculas) + `score(episode)` puro: +2 título / +1 descripción, ubicación obligatoria (Lleida / Lérida), palabra entera.
- `grab.py` — máquina de estado `queued→resolving→downloading→keys→decrypting→remuxing→verifying→done|failed|cancelled`; yt-dlp; pywidevine (PSSH + default_KID + licencia; fallbacks); `mp4decrypt`; `ffmpeg -c copy -movflags +faststart`; `ffprobe`; movimiento atómico; cancelación `threading.Event`; `on_event(dict)`; `GrabError` clasificado; reintentos exponenciales (3, solo red/licencia).
- `watcher.py` — `Watcher` (APScheduler, jitter, horario activo, dedupe GUID, revalidación sesión cada 10, backoff, eventos `match|session_expired|error`).
- `state.py` — `PollState` + escritura atómica (`os.replace`); **write-before-notify**: GUID persistido antes de notificar.
- `notify.py` — `send_toast` (winotify) + `send_webhook`.
- `env.py` — `preflight() -> list[Finding]`, nunca lanza; comandos `winget`; espacio en disco (2 GiB).
- `logging_setup.py` — structlog consola + archivo rotativo; nunca registra cookies/secretos.
- `exceptions.py` — `GrabError` + `GRAB_ERROR_CODES`.
- `cli.py` — `argparse`: `preflight`, `grab <url>`, `watch [--once]`, `cookies <path>`, `state reset`, `--selftest`.

### Interfaz (`ui/`)
- `app.py`, `main_window.py`, `views/`, `widgets/`, `workers/` (`grab_worker`, `watch_manager`).
- `QThread` por trabajo envolviendo `grab.grab`; `on_event` → señal → hilo GUI.
- `resources/theme.qss`, `resources/icons/*.svg`, `theme.py`.

## Flujo de datos

```
Mediaset Infinity (HTTPX/Netscape cookies)
   → listing.fetch_episodes → Episode
   → match.score (Marc + Lleida/Lérida)
   → state.save (persistir ANTES de notificar) → evento match → notify (+webhook)
   → grab.grab(url) → máquina de estado
       yt-dlp (+ --allow-unplayable-formats por pista si DRM)
       → MPD (ContentProtection, default_KID, licencia)
       → pywidevine (.wvd + licencia) → claves kid:key
       → mp4decrypt → ffmpeg -c copy +faststart → ffprobe
       → movimiento atómico → AllaTu_{date}_{slug}.mp4
```

## Concurrencia

Todo el núcleo es síncrono; la GUI envuelve cada `grab` en un `QThread` y
marshalling `on_event(dict)` a la GUI. `Watcher` usa su propio hilo de
APScheduler; `WatchManager` reemite eventos en el hilo Qt. No hay estado global
mutable ni base de datos.

## Reglas

- No se registran valores de cookies ni secretos (scrubber de `structlog`).
- Cancelar a mitad de descarga no deja archivos parciales en la carpeta de salida (el core limpia el temporal; el movimiento es atómico tras verificación).
- Claves inválidas no se reintentan.
- Salida se sanea para NTFS; plantilla `AllaTu_{date}_{slug}`; aborta con < 2 GiB libres.
