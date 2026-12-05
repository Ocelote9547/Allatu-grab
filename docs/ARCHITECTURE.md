# Arquitectura

Herramienta de un solo proceso, síncrona en el núcleo, con una capa Qt fina por encima.

## Mapa de módulos

| Módulo | Responsabilidad |
| --- | --- |
| `config` | Ajustes con precedencia kwargs > entorno > config.json > defecto |
| `state` | Estado de sondeo en JSON, escritura atómica con fsync |
| `env` | Preflight; devuelve hallazgos, nunca lanza |
| `net` | Cliente httpx único, cookies Netscape incluido `#HttpOnly_` |
| `mediaset` | Endpoints y hosts. Única fuente de verdad de URLs |
| `listing` | Descarga y parseo del listado; `parse_episodes` es puro |
| `match` | Normalización y puntuación. Sin E/S |
| `grab` | Máquina de estados de descarga, DRM, publicación atómica |
| `watcher` | Scheduler, dedupe por GUID, backoff |
| `notify` | Toast y webhook, ambos best-effort |
| `cli` | Subcomandos y `--selftest` |
| `ui/*` | Vistas, widgets y workers. Sin lógica de descarga |

## Flujo

`cli`/`ui` → `grab.grab` → `resolving` (valida host, yt-dlp) → `downloading` (pistas o archivo directo) → `keys` (MPD → pywidevine → override) → `decrypting` → `remuxing` → `verifying` → publicación atómica.

`watcher` → `fetch_episodes` → `match.score` → `save_state` → evento `match` → toast / descarga.

## Invariantes

1. El GUID se persiste antes de notificar.
2. La clave inválida no se reintenta; solo red y licencia.
3. Ningún archivo llega a la carpeta de salida sin verificación previa.
4. El núcleo no importa Qt; la UI no reimplementa descarga.
