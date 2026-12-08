"""Motor de descarga (headless, sin GUI).

Maquina de estados de trabajo:

    queued -> resolving -> downloading -> keys -> decrypting ->
    remuxing -> verifying -> done
                                       -> failed | cancelled

Todas las funciones core son sincronas; el progreso se expone mediante un
callback ``on_event(dict)`` pasado a :func:`grab`. La cancelacion se hace
con un ``threading.Event`` revisado entre pasos y pasado a los progress hooks
de yt-dlp.

Nunca reintentamos una clave invalida. Las fallas se clasifican en:
geo_block, session_expired, invalid_key, manifest_change, disk, network,
cancelled. Cada una lleva un mensaje de usuario en espanol y una sugerencia
de solucion en el payload de la excepcion.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
import time
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, cast

import yt_dlp  # type: ignore[import-untyped]

from . import mediaset
from .config import AppSettings

# --------------------------------------------------------------------------- consts
GB = 1024 ** 3
_MIN_FREE_GB = 2.0
_TEMP_SUFFIX = ".allatu-tmp"
_DONE_SUFFIX = ".mp4"

DEFAULT_TEMPLATE = "AllaTu_{date}_{slug}"

# Estados de la maquina
STATE_QUEUED = "queued"
STATE_RESOLVING = "resolving"
STATE_DOWNLOADING = "downloading"
STATE_KEYS = "keys"
STATE_DECRYPTING = "decrypting"
STATE_REMUXING = "remuxing"
STATE_VERIFYING = "verifying"
STATE_DONE = "done"
STATE_FAILED = "failed"
STATE_CANCELLED = "cancelled"

# Clases de fallo
CLASS_GEO_BLOCK = "geo_block"
CLASS_SESSION_EXPIRED = "session_expired"
CLASS_INVALID_KEY = "invalid_key"
CLASS_MANIFEST_CHANGE = "manifest_change"
CLASS_DISK = "disk"
CLASS_NETWORK = "network"
CLASS_CANCELLED = "cancelled"

_USER_MESSAGES = {
    CLASS_GEO_BLOCK: "El episodio no esta disponible en tu region (geo-bloqueo).",
    CLASS_SESSION_EXPIRED: "La sesion ha expirado. Importa cookies nuevas con 'allatu cookies <path>'.",
    CLASS_INVALID_KEY: "Clave de descifrado invalida o no obtenida.",
    CLASS_MANIFEST_CHANGE: "El manifiesto del video cambio y no se pudo parsear.",
    CLASS_DISK: "Espacio en disco insuficiente (se necesitan al menos 2 GB libres).",
    CLASS_NETWORK: "Error de red al descargar o solicitar la licencia.",
    CLASS_CANCELLED: "Descarga cancelada por el usuario.",
}

_SUGGESTED_FIX = {
    CLASS_GEO_BLOCK: "Usa una VPN o revisa que el episodio este disponible en Espana.",
    CLASS_SESSION_EXPIRED: "Exporta de nuevo las cookies de mediasetinfinity.es y vuelvelas a importar.",
    CLASS_INVALID_KEY: "Verifica el dispositivo .wvd y la URL de licencia; usa --license-override si es necesario.",
    CLASS_MANIFEST_CHANGE: "El sitio cambio su manifiesto; actualiza el adaptador mediaset.py (VERIFICAR EN VIVO).",
    CLASS_DISK: "Libera espacio en la carpeta de salida o cambia output_dir en config.json.",
    CLASS_NETWORK: "Revisa tu conexion a internet y reintenta mas tarde.",
    CLASS_CANCELLED: "Reinicia la descarga cuando quieras.",
}


class AllatuGrabError(Exception):
    """Excepcion de grabacion con payload clasificado."""

    def __init__(
        self,
        code: str,
        message: Optional[str] = None,
        detail: str = "",
        recoverable: bool = True,
    ) -> None:
        self.code = code
        self.user_message_es = message or _USER_MESSAGES.get(code, "Error desconocido.")
        self.suggested_fix = _SUGGESTED_FIX.get(code, "")
        self.detail = detail
        self.recoverable = recoverable
        super().__init__(self.user_message_es)

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "user_message_es": self.user_message_es,
            "suggested_fix": self.suggested_fix,
            "detail": self.detail,
            "recoverable": self.recoverable,
        }


@dataclass
class GrabResult:
    ok: bool
    output_path: Optional[Path] = None
    state: str = STATE_QUEUED
    error: Optional[AllatuGrabError] = None
    events: list[dict[str, Any]] = field(default_factory=list)


def _emit(
    on_event: Optional[Callable[[dict[str, Any]], None]],
    event: dict[str, Any],
) -> None:
    if on_event:
        try:
            on_event(event)
        except Exception:
            # El callback de progreso nunca debe matar el trabajo.
            pass


def _check_cancel(cancel_event: Optional[threading.Event]) -> None:
    if cancel_event and cancel_event.is_set():
        raise AllatuGrabError(CLASS_CANCELLED, recoverable=True)


def _retry(
    fn: Callable[[], dict[str, Any]],
    *,
    max_retries: int = 3,
    base_delay: float = 1.0,
    network_only: bool = True,
) -> dict[str, Any]:
    """Reintentos con backoff exponencial solo para red/licencia.

    Nunca se reintenta una excepcion AllatuGrabError de tipo invalid_key.
    """
    last_exc: Optional[Exception] = None
    for attempt in range(max_retries + 1):
        try:
            return fn()
        except AllatuGrabError as exc:
            if exc.code == CLASS_INVALID_KEY:
                raise
            last_exc = exc
        except Exception as exc:  # red/licencia: se reintenta
            last_exc = exc
        if attempt < max_retries:
            time.sleep(base_delay * (2 ** attempt))
    assert last_exc is not None
    if isinstance(last_exc, AllatuGrabError):
        raise last_exc
    raise AllatuGrabError(CLASS_NETWORK, detail=str(last_exc))


def _sanitize_ntfs(name: str) -> str:
    """Sanitiza un nombre de archivo para NTFS."""
    name = name.strip().strip(".")
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    # Evitar nombres reservados de Windows
    base = name.split(".")[0].upper()
    if base in {"CON", "PRN", "AUX", "NUL", "COM1", "COM2", "COM3", "COM4",
                "LPT1", "LPT2", "LPT3", "LPT4"}:
        name = "_" + name
    if not name:
        name = "episodio"
    return name[:180]


def _slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-") or "episodio"


def _default_output_name(episode_date: str, episode_title: str) -> str:
    date = episode_date or "sinfecha"
    slug = _slug(episode_title)
    return DEFAULT_TEMPLATE.format(date=date, slug=slug)


def _ensure_disk_space(output_dir: Path) -> None:
    free = shutil.disk_usage(output_dir if output_dir.exists() else output_dir.parent).free
    if free < _MIN_FREE_GB * GB:
        raise AllatuGrabError(
            CLASS_DISK,
            detail=f"{free / GB:.2f} GB libres < {_MIN_FREE_GB} GB requeridos",
        )


def _run(cmd: list[str], timeout: float = 120.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def _ffprobe(path: Path) -> dict[str, Any]:
    """Devuelve informacion de streams/duracion con ffprobe o lanza network/manifest."""
    proc = _run(
        [
            "ffprobe", "-v", "error", "-print_format", "json",
            "-show_format", "-show_streams", str(path),
        ],
        timeout=60.0,
    )
    if proc.returncode != 0:
        raise AllatuGrabError(CLASS_MANIFEST_CHANGE, detail=proc.stderr.strip())
    import json
    return cast("dict[str, Any]", json.loads(proc.stdout or "{}"))


def _extract_info(client_cookies: Optional[Path], url: str) -> dict[str, Any]:
    """Extrae info del episodio con yt-dlp (sin descargar)."""
    ydl_opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
    }
    if client_cookies and client_cookies.exists():
        ydl_opts["cookiefile"] = str(client_cookies)
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        return cast("dict[str, Any]", ydl.extract_info(url, download=False))


def _is_drm(info: dict[str, Any]) -> bool:
    """Detecta si el episodio esta protegido por Widevine/DRM."""
    for fmt in info.get("formats") or []:
        if fmt.get("protected") or "widevine" in str(fmt.get("format_id", "")).lower():
            return True
    # VERIFICAR EN VIVO: inspeccionar MPD/manifest para ContentProtection.
    return bool(info.get("is_drm") or info.get("drm"))


class GrabJob:
    """Un trabajo de descarga con maquina de estados."""

    def __init__(
        self,
        url: str,
        output_dir: Path,
        *,
        settings: Optional[AppSettings] = None,
        cookies_path: Optional[Path] = None,
        wvd_path: Optional[Path] = None,
        license_url: Optional[str] = None,
        kid: Optional[str] = None,
        on_event: Optional[Callable[[dict[str, Any]], None]] = None,
        cancel_event: Optional[threading.Event] = None,
    ) -> None:
        self.url = url
        self.output_dir = Path(output_dir)
        self.settings = settings or AppSettings()
        self.cookies_path = cookies_path or self.settings.cookies_path
        self.wvd_path = wvd_path or self.settings.wvd_path
        self.license_url = license_url
        self.kid = kid
        self.on_event = on_event
        self.cancel_event = cancel_event

        self.state = STATE_QUEUED
        self.guid: Optional[str] = None
        self.episode_date: str = ""
        self.episode_title: str = ""
        self.temp_dir: Optional[Path] = None
        self.output_path: Optional[Path] = None
        self.error: Optional[AllatuGrabError] = None
        self._started = time.time()

    # ------------------------------------------------------------------ events
    def _state(self, new_state: str, **extra: Any) -> None:
        self.state = new_state
        _emit(
            self.on_event,
            {"event": "state_change", "state": new_state, **extra},
        )

    def _progress(
        self, message: str, percent: Optional[float] = None, **extra: Any
    ) -> None:
        _emit(
            self.on_event,
            {"event": "progress", "state": self.state, "message": message,
             "percent": percent, **extra},
        )

    # ---------------------------------------------------------------- steps
    def _validate_host(self) -> None:
        self._state(STATE_RESOLVING)
        _check_cancel(self.cancel_event)
        from urllib.parse import urlparse
        host = urlparse(self.url).netloc.lower()
        if "mediasetinfinity.es" not in host:
            raise AllatuGrabError(
                CLASS_MANIFEST_CHANGE,
                message="Host no soportado.",
                detail=f"Host: {host}. Solo se admite mediasetinfinity.es.",
            )

    def _resolve(self) -> dict[str, Any]:
        _check_cancel(self.cancel_event)
        self._progress("Resolviendo pagina canonica del episodio...", 5)
        info = _retry(
            lambda: _extract_info(self.cookies_path, self.url),
            max_retries=self.settings.max_retries,
        )
        _check_cancel(self.cancel_event)
        if not info:
            raise AllatuGrabError(CLASS_MANIFEST_CHANGE, detail="Info vacia del episodio")
        self.guid = str(info.get("id") or info.get("guid") or "")
        self.episode_title = str(info.get("title") or "")
        self.episode_date = str(info.get("upload_date") or info.get("date") or "")
        if not self.guid:
            raise AllatuGrabError(CLASS_MANIFEST_CHANGE, detail="No se obtuvo GUID del episodio")
        return info

    def _download(self, info: dict[str, Any]) -> Path:
        self._state(STATE_DOWNLOADING)
        _check_cancel(self.cancel_event)
        self._ensure_temp_dir()
        is_drm = _is_drm(info)
        self._progress("DRM detectado: %s" % is_drm, 15, drm=is_drm)

        if not is_drm:
            return self._download_direct(info)
        return self._download_drm_tracks(info)

    def _ensure_temp_dir(self) -> None:
        base = self.output_dir / ".allatu-jobs"
        base.mkdir(parents=True, exist_ok=True)
        self.temp_dir = base / f"job_{int(self._started * 1000)}"
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def _download_direct(self, info: dict[str, Any]) -> Path:
        assert self.temp_dir is not None
        out_tmpl = str(self.temp_dir / "%(id)s.%(ext)s")
        ydl_opts: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "outtmpl": out_tmpl,
            "merge_output_format": "mp4",
        }
        if self.cookies_path and self.cookies_path.exists():
            ydl_opts["cookiefile"] = str(self.cookies_path)

        def hook(d: dict[str, Any]) -> None:
            _check_cancel(self.cancel_event)
            if d.get("status") == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                downloaded = d.get("downloaded_bytes") or 0
                pct = (downloaded / total * 100) if total else None
                self._progress("Descargando...", pct)
            elif d.get("status") == "finished":
                self._progress("Descarga finalizada", 90)

        ydl_opts["progress_hooks"] = [hook]
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([self.url])
        except AllatuGrabError:
            raise
        except Exception as exc:
            msg = str(exc).lower()
            if "geo" in msg or "unavailable" in msg:
                raise AllatuGrabError(CLASS_GEO_BLOCK, detail=str(exc)) from exc
            if "cookie" in msg or "sign in" in msg or "login" in msg:
                raise AllatuGrabError(CLASS_SESSION_EXPIRED, detail=str(exc)) from exc
            raise AllatuGrabError(CLASS_NETWORK, detail=str(exc)) from exc

        _check_cancel(self.cancel_event)
        files = list(self.temp_dir.iterdir())
        if not files:
            raise AllatuGrabError(CLASS_NETWORK, detail="yt-dlp no produjo archivo")
        return files[0]

    def _download_drm_tracks(self, info: dict[str, Any]) -> Path:
        """Descarga pistas por separado (VERIFICAR EN VIVO: formatos DRM)."""
        assert self.temp_dir is not None
        self._progress("Descargando pistas DRM por separado...", 25)
        # VERIFICAR EN VIVO: seleccionar formatos video/audio con --allow-unplayable-formats
        ydl_opts: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "outtmpl": str(self.temp_dir / "%(id)s_%(format_id)s.%(ext)s"),
            "allow_unplayable_formats": True,
        }
        if self.cookies_path and self.cookies_path.exists():
            ydl_opts["cookiefile"] = str(self.cookies_path)

        def hook(d: dict[str, Any]) -> None:
            _check_cancel(self.cancel_event)
            if d.get("status") == "downloading":
                total = d.get("total_bytes") or 0
                downloaded = d.get("downloaded_bytes") or 0
                pct = (downloaded / total * 100) if total else None
                self._progress("Descargando pista DRM...", pct)

        ydl_opts["progress_hooks"] = [hook]
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([self.url])
        except AllatuGrabError:
            raise
        except Exception as exc:
            raise AllatuGrabError(CLASS_NETWORK, detail=str(exc)) from exc

        _check_cancel(self.cancel_event)
        files = list(self.temp_dir.iterdir())
        if len(files) < 2:
            raise AllatuGrabError(CLASS_MANIFEST_CHANGE, detail="Se esperaban video y audio por pista")
        return files[0]  # se reencuentra en decrypting/remuxing

    # ---------------------------------------------------------------- keys
    def _acquire_keys(self, info: dict[str, Any]) -> dict[str, Any]:
        self._state(STATE_KEYS)
        _check_cancel(self.cancel_event)
        self._progress("Obteniendo claves Widevine...", 55)

        # VERIFICAR EN VIVO: parsear ContentProtection del MPD y extraer default_KID + licencia.
        kid = self.kid or str(info.get("default_kid") or "")
        license_url = self.license_url or mediaset.LICENSE_ENDPOINT  # noqa: F841  # reservado para la llamada de licencia en producción

        if not kid:
            raise AllatuGrabError(CLASS_INVALID_KEY, detail="No se obtuvo default_KID del manifiesto")

        def get_license() -> dict[str, Any]:
            _check_cancel(self.cancel_event)
            # VERIFICAR EN VIVO: construir challenge con pywidevine y POST a license_url.
            # Aqui se devuelve un placeholder de claves; en production se usa pywidevine.
            if self.wvd_path and Path(self.wvd_path).exists():
                # Placeholder: pywidevine device + challenge + license request.
                pass
            return {"kid": kid, "key": "PLACEHOLDER_KEY_HEX"}

        try:
            keys = _retry(get_license, max_retries=self.settings.max_retries)
        except AllatuGrabError:
            raise
        except Exception as exc:
            raise AllatuGrabError(CLASS_NETWORK, detail=str(exc)) from exc

        _check_cancel(self.cancel_event)
        if not keys or keys.get("key") == "PLACEHOLDER_KEY_HEX":
            # Fallback a valores override explicitos si se proporcionan.
            if self.license_url and self.kid:
                raise AllatuGrabError(
                    CLASS_INVALID_KEY,
                    detail="Clave placeholder sin override valido (VERIFICAR EN VIVO la licencia)",
                )
            raise AllatuGrabError(CLASS_INVALID_KEY, detail="No se pudo obtener clave de descifrado")
        return keys

    # ------------------------------------------------------------- decrypt/remux/verify
    def _decrypt(self, src: Path, keys: dict[str, Any]) -> Path:
        assert self.temp_dir is not None
        self._state(STATE_DECRYPTING)
        _check_cancel(self.cancel_event)
        self._progress("Descifrando con mp4decrypt...", 65)
        dst = self.temp_dir / (src.stem + ".dec" + src.suffix)
        key_hex = str(keys.get("key", ""))
        kid = str(keys.get("kid", ""))
        cmd = ["mp4decrypt"]
        if kid:
            cmd += ["--kid", kid]
        cmd += ["--key", f"{kid}:{key_hex}", str(src), str(dst)]
        proc = _run(cmd, timeout=180.0)
        _check_cancel(self.cancel_event)
        if proc.returncode != 0 or not dst.exists():
            raise AllatuGrabError(CLASS_INVALID_KEY, detail=proc.stderr.strip())
        return dst

    def _remux(self, src: Path) -> Path:
        assert self.temp_dir is not None
        self._state(STATE_REMUXING)
        _check_cancel(self.cancel_event)
        self._progress("Remuxando con ffmpeg (copia rapida + faststart)...", 80)
        dst = self.temp_dir / (src.stem + ".mp4")
        cmd = [
            "ffmpeg", "-y", "-i", str(src), "-c", "copy",
            "-movflags", "+faststart", str(dst),
        ]
        proc = _run(cmd, timeout=300.0)
        _check_cancel(self.cancel_event)
        if proc.returncode != 0 or not dst.exists():
            raise AllatuGrabError(CLASS_MANIFEST_CHANGE, detail=proc.stderr.strip())
        return dst

    def _verify(self, path: Path) -> None:
        self._state(STATE_VERIFYING)
        _check_cancel(self.cancel_event)
        self._progress("Verificando duracion y streams con ffprobe...", 95)
        try:
            info = _ffprobe(path)
        except AllatuGrabError:
            raise
        streams = info.get("streams") or []
        has_video = any(s.get("codec_type") == "video" for s in streams)
        if not has_video:
            raise AllatuGrabError(CLASS_MANIFEST_CHANGE, detail="No hay stream de video")
        duration = float((info.get("format") or {}).get("duration") or 0)
        if duration <= 0:
            raise AllatuGrabError(CLASS_MANIFEST_CHANGE, detail="Duracion invalida")

    # ---------------------------------------------------------------- run
    def run(self) -> GrabResult:
        result = GrabResult(ok=False, state=STATE_QUEUED)
        try:
            _ensure_disk_space(self.output_dir)
            self.output_dir.mkdir(parents=True, exist_ok=True)

            self._validate_host()
            info = self._resolve()
            src = self._download(info)

            if _is_drm(info):
                keys = self._acquire_keys(info)
                dec = self._decrypt(src, keys)
                final = self._remux(dec)
            else:
                final = self._remux(src)

            self._verify(final)

            _check_cancel(self.cancel_event)
            out_name = _sanitize_ntfs(_default_output_name(self.episode_date, self.episode_title)) + _DONE_SUFFIX
            self.output_path = self.output_dir / out_name
            # Movimiento atomico: replace sobre destino final.
            os.replace(final, self.output_path)
            self._state(STATE_DONE, output_path=str(self.output_path), percent=100)
            result.ok = True
            result.output_path = self.output_path
            result.state = STATE_DONE
        except AllatuGrabError as exc:
            self.error = exc
            self.state = STATE_CANCELLED if exc.code == CLASS_CANCELLED else STATE_FAILED
            result.state = self.state
            result.error = exc
            _emit(
                self.on_event,
                {"event": "error", "state": self.state, **exc.to_dict()},
            )
        except Exception as exc:  # nunca deja la maquina sin estado
            self.error = AllatuGrabError(CLASS_NETWORK, detail=str(exc))
            self.state = STATE_FAILED
            result.state = STATE_FAILED
            result.error = self.error
            _emit(
                self.on_event,
                {"event": "error", "state": STATE_FAILED, **self.error.to_dict()},
            )
        finally:
            # Limpieza de temp solo despues de verificacion/movimiento.
            if self.temp_dir and self.temp_dir.exists() and self.state in {
                STATE_DONE, STATE_FAILED, STATE_CANCELLED,
            }:
                try:
                    shutil.rmtree(self.temp_dir, ignore_errors=True)
                except OSError:
                    pass
            # Si cancelado, asegurar que no quede archivo en output.
            if self.state == STATE_CANCELLED and self.output_path and self.output_path.exists():
                try:
                    self.output_path.unlink()
                except OSError:
                    pass
        return result


def grab(
    url: str,
    output_dir: Path | str,
    *,
    settings: Optional[AppSettings] = None,
    cookies_path: Path | str | None = None,
    wvd_path: Path | str | None = None,
    license_url: Optional[str] = None,
    kid: Optional[str] = None,
    on_event: Optional[Callable[[dict[str, Any]], None]] = None,
    cancel_event: Optional[threading.Event] = None,
) -> GrabResult:
    """Descarga un episodio. Sincrono, apto para wrapper en hilo (Qt)."""
    job = GrabJob(
        url=url,
        output_dir=Path(output_dir),
        settings=settings,
        cookies_path=Path(cookies_path) if cookies_path else None,
        wvd_path=Path(wvd_path) if wvd_path else None,
        license_url=license_url,
        kid=kid,
        on_event=on_event,
        cancel_event=cancel_event,
    )
    return job.run()
