# allatu-grabber — Arquitectura

Documento de una página: mapa de módulos y flujo de datos. Público objetivo:
ingeniero que mantenga o extienda la herramienta.

## 1. Capas

```
presentación (Qt)  ──>  núcleo headless (síncrono)  ──>  red/binarios externos
src/allatu_grabber/qt/              src/allatu_grabber/*.py          yt-dlp, ffmpeg, ffprobe, mp4decrypt
```

- **Núcleo (headless):** toda la lógica de descarga, vigilancia, match, configuración,
  estado, red y notificaciones. Síncrono, sin GUI, sin ORM, sin base de datos.
  Importable y ejecutable por la futura capa Qt o por la CLI.
- **Presentación (Qt):** `QThread` workers que envuelven el núcleo y trasladan eventos
  a la GUI mediante señales. Nunca bloquea el bucle de eventos.
- No se reimplementa lógica de descarga en la UI.

## 2. Mapa de módulos (núcleo)

| Módulo | Responsabilidad |
|--------|-----------------|
| `config.py` | `AppSettings` (pydantic-settings): `config.json` en `%LOCALAPPDATA%\allatu-grabber`, output dir, cookies, `.wvd`, keyword, poll interval, horario activo, auto-download, retención, timeouts, reintentos, espacio mínimo. |
| `state.py` | `state.json` atómico (write tmp + replace): set de GUIDs vistos, `newest_guid`, `last_poll`. Semántica write-before-notify. |
| `env.py` | `run_preflight()`: Python, binarios (`--version`), `.wvd` legible, cookies, espacio en disco. Devuelve lista de `Finding` tipados; **nunca lanza**. |
| `net.py` | Fábrica única de `httpx.Client` (timeouts, UA, cookies Netscape) y `load_netscape_cookies`. |
| `mediaset.py` | Adaptador de endpoints: URL del listado, feed theplatform (`data-cs-override_id`), patrón `videoPageUrl`, endpoint de licencia (placeholder `VERIFICAR EN VIVO`). |
| `listing.py` | `fetch_episodes()`: recorre el feed paginado, normaliza episodios (`guid, date, title, description, thumbnail, canonical_url`), **se detiene al llegar a GUIDs vistos**. |
| `match.py` | `normalize()` (NFKD, sin acentos, minúsculas) y `score(episode) -> int`: 2 mismo frase, 1 frases separadas, 0 si falta nombre o localidad. La localidad sola no basta. |
| `grab.py` | `grab()` / `GrabJob`: máquina de estados `queued → resolving → downloading → keys → decrypting → remuxing → verifying → done | failed | cancelled`. Clasificación de fallos (`geo_block`, `session_expired`, `invalid_key`, `manifest_change`, `disk`, `network`, `cancelled`) con mensaje en español y sugerencia. Callback `on_event(dict)` y cancelación vía `threading.Event`. |
| `watcher.py` | `EpisodeWatcher`: poll periódico (APScheduler con jitter), guardia de horario activo, dedupe por GUID visto, revalidación de sesión cada 10 ciclos, backoff exponencial. Eventos tipados: `match`, `session_expired`, `error`. |
| `notify.py` | `Notifier`: toast `winotify` (miniatura + acciones), webhook POST JSON. Degrada silenciosamente sin winotify (Linux). |
| `logging_setup.py` | `structlog` a consola y archivo rotativo. **Nunca registra valores de cookie/secreto.** |
| `cli.py` | `argparse`: `preflight [--selftest]`, `grab <url>`, `watch [--once]`, `cookies <path>`, `state reset`. |
| `__main__.py` | Punto de entrada `python -m allatu_grabber`. |

## 3. Flujo de datos

### Descarga de un episodio (`grab`)
1. CLI/Qt pasa la URL al worker `GrabWorker` (QThread) → `grab(url, output_dir, ...)`.
2. `grab` valida el host (`mediasetinfinity.es`), resuelve la página canónica con yt-dlp (`_resolve`), detecta DRM.
3. Si no hay DRM: descarga directa con yt-dlp a carpeta temporal por job.
4. Si hay DRM: obtiene claves (Widevine/MPD `ContentProtection`, `default_KID`, licencia; placeholder pendiente de verificar en vivo), `mp4decrypt`, `ffmpeg -c copy -movflags +faststart`, `ffprobe` para verificar duración/streams.
5. Movimiento atómico (`os.replace`) a `AllaTu_{date}_{slug}.mp4`. Limpieza del temp solo tras verificación. Si se cancela, no queda archivo en output.

### Vigilancia de coincidencias (`watcher`)
1. `EpisodeWatcher.poll_once()` llama a `listing.fetch_episodes(seen_guids=state.seen)`.
2. Para cada episodio nuevo, `match.score()` evalúa la descripción (concursante + localidad).
3. **Write-before-notify:** `state.mark_seen(guid)` persiste el GUID **antes** de emitir `match` y de notificar/descargar. Así un reinicio nunca re-notifica.
4. Se emite evento `match` (con `guid, title, date, score, thumbnail, url`) y `Notifier.notify_match()` (toast + webhook).
5. Si `auto_download`, se llama a `grab()` sobre el `canonical_url`.

## 4. Manejo de errores

Cada fallo de `grab` se clasifica con un código, un mensaje de usuario en español y una
sugerencia de solución (`AllatuGrabError.to_dict()`). La UI los muestra en la tarjeta de
progreso y en un toast. Nunca hay `except` bare ni estado mutable global.

## 5. Configuración y estado

- `config.json` y `state.json` viven en `%LOCALAPPDATA%\allatu-grabber` (Windows) o
  `~/.config/allatu-grabber` (Linux), sobrescribibles con `ALLATU_CONFIG_DIR` /
  `ALLATU_CONFIG_FILE`.
- Las variables de entorno (`ALLATU_*`) tienen prioridad sobre `config.json`, que tiene
  prioridad sobre los valores por defecto.

## 6. Puntos de entrada

- `allatu-grabber` → `allatu_grabber.cli:main` (CLI).
- `allatu-grabber-gui` → `allatu_grabber.qt.app:main` (PySide6).
- `python -m allatu_grabber` → CLI.

## 7. Incertidumbres aisladas

Todo endpoint no confirmado contra el servidor real vive en `mediaset.py` con docstring
`VERIFICAR EN VIVO` (licencia Widevine, MPD/manifest, familia de API). El núcleo no
depende de ellos directamente.
