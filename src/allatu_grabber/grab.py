"""Maquina de estado de la tarea de descarga (grab).

Estados: queued -> resolving -> downloading -> keys -> decrypting -> remuxing ->
verifying -> done | failed | cancelled. El estado ``progress`` es transitorio y
no terminal.

Todo es sincrono; el progreso se reporta por ``on_event(dict)`` y la cancelacion
se impulsa con ``threading.Event``.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast
from urllib.parse import urlparse

import httpx
import yt_dlp  # type: ignore[import-untyped]
from yt_dlp.utils import DownloadError  # type: ignore[import-untyped]

from .config import DEFAULT_TEMPLATE, MIN_FREE_BYTES, Settings
from .exceptions import GrabError
from .listing import Episode
from .match import normalize
from .mediaset import ALLOWED_HOST_SUFFIXES, ALLOWED_HOSTS, LICENSE_ENDPOINT
from .net import build_client

_DONE = "done"
_FAILED = "failed"
_CANCELLED = "cancelled"
_MAX_RETRIES = 3
_PROGRESS_MIN_INTERVAL = 0.4

_NTFS_RESERVED = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)
_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


class _UserCancel(Exception):
    """Cancelacion interna; se convierte en GrabError(code=cancelled)."""


@dataclass
class GrabResult:
    state: str
    output_path: Path | None = None
    error: GrabError | None = None
    events: list[dict[str, object]] = field(default_factory=list)


def sanitize_filename(name: str, *, max_len: int = 120) -> str:
    """Sanea un nombre para NTFS: caracteres invalidos, reservados, extremos."""
    cleaned = _INVALID_FILENAME_CHARS.sub("", name)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if not cleaned:
        return ""
    if cleaned.split(".")[0].upper() in _NTFS_RESERVED:
        cleaned = "_" + cleaned
    return cleaned[:max_len].rstrip(" .")


def slugify(text: str, *, max_len: int = 80) -> str:
    text = normalize(text)
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    text = re.sub(r"[\s_-]+", "_", text).strip("_")
    return text[:max_len]


def _fmt_speed(speed: object) -> str:
    if not isinstance(speed, (int, float)) or speed <= 0:
        return "—"
    value = float(speed)
    for unit in ("B/s", "KB/s", "MB/s"):
        if value < 1024:
            return f"{value:.0f} {unit}"
        value /= 1024
    return f"{value:.1f} GB/s"


def _fmt_eta(eta: object) -> str:
    if not isinstance(eta, (int, float)) or eta < 0:
        return "—"
    total = int(eta)
    minutes, seconds = divmod(total, 60)
    return f"{minutes}m {seconds:02d}s" if minutes else f"{seconds}s"


class GrabJob:
    def __init__(
        self,
        url: str,
        *,
        on_event: Callable[[dict[str, object]], None] | None = None,
        cancel: threading.Event | None = None,
        settings: Settings | None = None,
        client: httpx.Client | None = None,
        wvd_path: Path | None = None,
        license_url: str | None = None,
        license_headers: dict[str, str] | None = None,
        default_kid: str | None = None,
        pssh_override: str | None = None,
        key_override: dict[str, str] | None = None,
        max_height: int | None = None,
    ) -> None:
        self.url = url
        self.on_event = on_event
        self.cancel = cancel or threading.Event()
        self.settings = settings or Settings.load()
        self.client = client or build_client(self.settings.cookies_path)
        self.wvd_path = wvd_path or self.settings.wvd_path
        self.license_url = license_url
        self.license_headers = dict(license_headers or {})
        self.default_kid = default_kid
        self.pssh_override = pssh_override
        self.max_height = max_height
        self.key_override = {
            str(k).replace("-", "").lower(): str(v) for k, v in (key_override or {}).items()
        }
        self._temp_dir: Path | None = None
        self._state = "queued"
        self._output: Path | None = None
        self._error: GrabError | None = None
        self._info: dict[str, object] = {}
        self._drm = False
        self._manifest_url: str | None = None
        self._mpd_default_kid: str | None = None
        self._mpd_pssh: str | None = None
        self._mpd_license_url: str | None = None
        self._episode: Episode | None = None
        self._source_files: list[Path] = []
        self._decrypted: list[Path] = []
        self._remuxed: Path | None = None
        self._keys: dict[str, str] = {}
        self._default_kid: str | None = None
        self._last_progress = 0.0
        self._cookiefile: Path | None = (
            self.settings.cookies_path if self.settings.cookies_path.is_file() else None
        )
        self._result = GrabResult(state="queued")

    # ------------------------------------------------------------------ emit
    def _emit(self, state: str, **extra: object) -> None:
        self._state = state
        event: dict[str, object] = {"type": "grab", "state": state}
        event.update(extra)
        self._result.events.append(event)
        if self.on_event is not None:
            self.on_event(event)

    def _check_cancel(self) -> None:
        if self.cancel.is_set():
            raise GrabError(
                "cancelled",
                "Descarga cancelada por el usuario.",
                "Vuelve a lanzar la descarga cuando quieras continuar.",
            )

    def _temp_path(self, name: str) -> Path:
        assert self._temp_dir is not None
        return self._temp_dir / name

    def _cleanup_temp(self) -> None:
        if self._temp_dir is not None:
            shutil.rmtree(self._temp_dir, ignore_errors=True)
            self._temp_dir = None

    # ---------------------------------------------------------------- runners
    def run(self) -> GrabResult:
        self._result = GrabResult(state="queued")
        try:
            self._emit("queued")
            self._check_cancel()
            self._step_resolving()
            self._check_cancel()
            self._step_downloading()
            self._check_cancel()
            if self._drm:
                self._step_keys()
                self._check_cancel()
                self._step_decrypting()
                self._check_cancel()
            self._step_remuxing()
            self._check_cancel()
            self._step_verifying()
            self._check_cancel()
            self._state = _DONE
            self._emit(_DONE, output_path=str(self._output) if self._output else None)
        except GrabError as exc:
            self._error = exc
            self._result.error = exc
            terminal = _CANCELLED if exc.code == "cancelled" else _FAILED
            self._state = terminal
            self._emit(terminal, code=exc.code, message=exc.user_message, fix=exc.fix)
        except Exception as exc:  # noqa: BLE001 - se convierte en error clasificado
            self._error = GrabError(
                "network",
                f"Error inesperado: {exc}",
                "Revisa el archivo de log y vuelve a intentarlo.",
                cause=exc,
            )
            self._result.error = self._error
            self._state = _FAILED
            self._emit(_FAILED, code="network", message=str(exc), fix=self._error.fix)
        finally:
            self._cleanup_temp()
        self._result.state = self._state
        return self._result

    # ---------------------------------------------------------------- steps
    def _step_resolving(self) -> None:
        self._emit("resolving", url=self.url)
        host = (urlparse(self.url).hostname or "").lower()
        if not self._host_allowed(host):
            raise GrabError(
                "network",
                f"Host no soportado: {host or '(desconocido)'}",
                "Usa una URL de Mediaset Infinity (mediasetinfinity.es).",
            )
        opts: dict[str, object] = {"quiet": True, "no_warnings": True, "extract_flat": False}
        if self._cookiefile is not None:
            opts["cookiefile"] = str(self._cookiefile)
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(self.url, download=False)
        except DownloadError as exc:
            raise self._classify_ydl_error(exc, "resolviendo") from exc
        if not info:
            raise GrabError(
                "manifest_change",
                "No se pudo resolver la pagina del episodio.",
                "Comprueba que la URL sea valida y publica.",
            )
        self._info = cast("dict[str, object]", info)
        formats = cast("list[dict[str, object]]", self._info.get("formats") or [])
        self._drm = bool(self._info.get("has_drm")) or any(
            bool(f.get("protection")) for f in formats
        )
        self._manifest_url = cast("str | None", self._info.get("manifest_url"))
        self._episode = Episode(
            guid=str(self._info.get("id") or ""),
            date=self._iso_date(self._info.get("upload_date")),
            title=str(self._info.get("title") or ""),
            description=str(self._info.get("description") or ""),
            thumbnail_url=cast("str | None", self._info.get("thumbnail")),
            canonical_url=str(self._info.get("webpage_url") or self.url),
        )

    @staticmethod
    def _host_allowed(host: str) -> bool:
        host = (host or "").lower()
        return host in ALLOWED_HOSTS or host.endswith(ALLOWED_HOST_SUFFIXES)

    @staticmethod
    def _iso_date(value: object) -> str:
        if not value:
            return ""
        text = str(value)
        if re.fullmatch(r"\d{8}", text):
            return f"{text[0:4]}-{text[4:6]}-{text[6:8]}"
        match = re.match(r"(\d{4}-\d{2}-\d{2})", text)
        return match.group(1) if match else text

    @staticmethod
    def _classify_ydl_error(exc: DownloadError, label: str) -> GrabError:
        message = str(exc).lower()
        if "geo" in message or "not available in your country" in message:
            code, user, fix = (
                "geo_block",
                "El contenido no esta disponible en tu region.",
                "Usa una VPN o revisa el pais de la cuenta de Mediaset.",
            )
        elif any(
            token in message
            for token in ("401", "403", "sign in", "inicia sesion", "premium", "suscrip")
        ):
            code, user, fix = (
                "session_expired",
                "Sesion expirada o sin permiso para ver el contenido.",
                "Vuelve a importar las cookies desde Ajustes.",
            )
        else:
            code, user, fix = (
                "network",
                f"Error de red resolviendo {label}.",
                "Comprueba la conexion a internet y vuelve a intentarlo.",
            )
        return GrabError(code, user, fix, cause=exc)

    def _step_downloading(self) -> None:
        self._emit("downloading", url=self.url, drm=self._drm)
        self._assert_disk_space()
        self._temp_dir = Path(tempfile.gettempdir()) / "allatu-grabber" / uuid.uuid4().hex
        self._temp_dir.mkdir(parents=True, exist_ok=True)
        if not self._drm:
            self._source_files = [self._ydl_download(self.url, self._temp_path("source"))]
            return
        formats = cast("list[dict[str, object]]", self._info.get("formats") or [])
        video = self._pick_track(formats, want_video=True)
        audio = self._pick_track(formats, want_audio=True)
        if video is None or audio is None:
            raise GrabError(
                "manifest_change",
                "No se encontraron pistas protegidas (video y audio) en el manifiesto.",
                "El manifiesto puede haber cambiado; revisa la URL.",
            )
        video_fid = cast(str, video["format_id"])
        audio_fid = cast(str, audio["format_id"])
        vpath = self._ydl_download(self.url, self._temp_path("track_video"), format_id=video_fid)
        apath = self._ydl_download(self.url, self._temp_path("track_audio"), format_id=audio_fid)
        self._source_files = [vpath, apath]

    def _assert_disk_space(self) -> None:
        output_dir = self.settings.output_dir
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            free = shutil.disk_usage(output_dir).free
        except OSError:
            return
        if free < MIN_FREE_BYTES:
            raise GrabError(
                "disk",
                f"Menos de 2 GB libres en {output_dir}.",
                "Libera espacio en disco y vuelve a intentarlo.",
            )

    def _pick_track(
        self,
        formats: list[dict[str, object]],
        *,
        want_video: bool = False,
        want_audio: bool = False,
    ) -> dict[str, object] | None:
        candidates: list[dict[str, object]] = []
        for fmt in formats:
            if not isinstance(fmt, dict) or not fmt.get("protection"):
                continue
            is_video = (fmt.get("vcodec") or "none") != "none"
            is_audio = (fmt.get("acodec") or "none") != "none"
            if want_video and not want_audio and is_video and not is_audio:
                height = fmt.get("height")
                if self.max_height and isinstance(height, int) and height > self.max_height:
                    continue
                candidates.append(fmt)
            elif want_audio and not want_video and is_audio and not is_video:
                candidates.append(fmt)
        if not candidates:
            return None

        def key(fmt: dict[str, object]) -> tuple[float, float, float]:
            return (
                float(cast(float, fmt.get("height") or 0)),
                float(cast(float, fmt.get("tbr") or 0)),
                float(cast(float, fmt.get("filesize") or 0)),
            )

        return max(candidates, key=key)

    def _ydl_download(self, url: str, output_base: Path, *, format_id: str | None = None) -> Path:
        """Descarga a ``output_base`` y devuelve el archivo real.

        yt-dlp anade su propia extension al outtmpl, asi que se resuelve el
        archivo resultante en vez de asumir la ruta.
        """
        opts: dict[str, object] = {
            "quiet": True,
            "no_warnings": True,
            "outtmpl": str(output_base) + ".%(ext)s",
            "merge_output_format": "mp4",
            "progress_hooks": [self._progress_hook],
        }
        if self._cookiefile is not None:
            opts["cookiefile"] = str(self._cookiefile)
        if format_id is not None:
            opts["format"] = format_id
            if self._drm:
                opts["allow_unplayable_formats"] = True
        else:
            opts["format"] = "bv*+ba/b"
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
        except _UserCancel:
            raise GrabError(
                "cancelled",
                "Descarga cancelada por el usuario.",
                "Vuelve a lanzar la descarga cuando quieras continuar.",
            ) from None
        except DownloadError as exc:
            raise self._classify_ydl_error(exc, "descargando") from exc
        return self._resolve_downloaded(output_base)

    def _resolve_downloaded(self, base: Path) -> Path:
        candidates = [
            p
            for p in base.parent.glob(base.name + ".*")
            if p.is_file() and p.suffix not in {".part", ".ytdl"}
        ]
        if not candidates:
            raise GrabError(
                "manifest_change",
                "La descarga termino sin producir ningun archivo.",
                "El manifiesto puede haber cambiado; revisa la URL.",
            )
        return max(candidates, key=lambda p: p.stat().st_size)

    def _progress_hook(self, d: dict[str, object]) -> None:
        if self.cancel.is_set():
            raise _UserCancel("cancelled by user")
        if d.get("status") != "downloading":
            return
        now = time.monotonic()
        if now - self._last_progress < _PROGRESS_MIN_INTERVAL:
            return
        self._last_progress = now
        total = d.get("total_bytes") or d.get("total_bytes_estimate")
        done = d.get("downloaded_bytes") or 0
        percent: int | None = None
        if isinstance(total, (int, float)) and total > 0:
            percent = int(float(done) * 100 / float(total))
        self._emit(
            "progress",
            percent=percent,
            speed=_fmt_speed(d.get("speed")),
            eta=_fmt_eta(d.get("eta")),
        )

    def _step_keys(self) -> None:
        self._emit("keys")
        self._load_mpd()
        license_url = self.license_url or self._mpd_license_url or LICENSE_ENDPOINT
        pssh = self.pssh_override or self._mpd_pssh
        kid_raw = self.default_kid or self._mpd_default_kid
        self._default_kid = kid_raw.replace("-", "").lower() if kid_raw else None
        keys = {str(k): str(v) for k, v in self.key_override.items()}
        if not keys and self.wvd_path.is_file() and pssh:
            keys = cast(
                "dict[str, str]",
                self._retry(
                    lambda: self._acquire_keys(license_url, pssh), label="licencia Widevine"
                ),
            )
        if not keys:
            raise GrabError(
                "invalid_key",
                "No se pudieron obtener las claves de descifrado.",
                "Consigue un device.wvd valido o configura claves explicitas.",
            )
        self._keys = {str(k).replace("-", "").lower(): str(v) for k, v in keys.items()}

    def _load_mpd(self) -> None:
        if self._manifest_url is None:
            return
        try:
            response = self.client.get(self._manifest_url, timeout=30.0)
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code in (401, 403):
                raise GrabError(
                    "session_expired",
                    "Sesion expirada o sin autorizacion para el manifiesto.",
                    "Vuelve a importar las cookies desde Ajustes.",
                ) from exc
            raise GrabError(
                "network",
                f"Fallo HTTP {exc.response.status_code} descargando el MPD.",
                "Comprueba la conexion y la URL del episodio.",
            ) from exc
        except httpx.RequestError as exc:
            raise GrabError(
                "network",
                "No se pudo conectar para descargar el manifiesto MPD.",
                "Comprueba la conexion a internet.",
            ) from exc
        self._parse_mpd_xml(response.text)

    def _parse_mpd_xml(self, xml_text: str) -> None:
        import xml.etree.ElementTree as ET

        root = ET.fromstring(xml_text)

        def local_tag(elem: ET.Element) -> str:
            tag = str(elem.tag)
            return tag.rsplit("}", 1)[-1] if "}" in tag else tag

        for elem in root.iter():
            tag = local_tag(elem)
            kid = elem.get("default_KID")
            if kid and not self._mpd_default_kid:
                self._mpd_default_kid = kid.strip()
            if tag != "ContentProtection":
                continue
            if "edef8ba9" not in elem.get("schemeIdUri", ""):
                continue
            for child in elem:
                child_tag = local_tag(child)
                if child_tag == "LicenseService":
                    url = (child.text or child.get("url") or "").strip()
                    if url and not self._mpd_license_url:
                        self._mpd_license_url = url
                elif child_tag == "pssh":
                    self._mpd_pssh = (child.text or "").strip()

    def _acquire_keys(self, license_url: str, pssh: str) -> dict[str, str]:
        from pywidevine.cdm import Cdm
        from pywidevine.device import Device
        from pywidevine.pssh import PSSH

        try:
            device = Device.load(self.wvd_path)
        except (ValueError, OSError) as exc:
            raise GrabError(
                "invalid_key",
                f"El archivo .wvd no se pudo cargar: {exc}",
                "Sustituye device.wvd por un dispositivo valido.",
                cause=exc,
            ) from exc
        cdm = Cdm.from_device(device)
        session_id = cdm.open()
        try:
            challenge = cdm.get_license_challenge(session_id, PSSH(pssh))
            response = self.client.post(
                license_url,
                content=challenge,
                headers=self.license_headers or None,
                timeout=30.0,
            )
            response.raise_for_status()
            cdm.parse_license(session_id, response.content)
            return {key.kid.hex: key.key.hex() for key in cdm.get_keys(session_id, "CONTENT")}
        finally:
            cdm.close(session_id)

    def _retry(self, func: Callable[[], object], *, label: str) -> object:
        delay = 1.0
        last: BaseException | None = None
        for attempt in range(1, _MAX_RETRIES + 1):
            self._check_cancel()
            try:
                return func()
            except GrabError:
                raise
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code in (401, 403):
                    raise GrabError(
                        "session_expired",
                        "Sesion expirada o sin autorizacion para la licencia.",
                        "Vuelve a importar las cookies desde Ajustes.",
                    ) from exc
                last = exc
                if attempt >= _MAX_RETRIES:
                    break
                self._sleep_with_cancel(delay)
                delay *= 2.0
            except (httpx.RequestError, subprocess.TimeoutExpired) as exc:
                last = exc
                if attempt >= _MAX_RETRIES:
                    break
                self._sleep_with_cancel(delay)
                delay *= 2.0
        raise GrabError(
            "network",
            f"Fallo de red en {label} tras {_MAX_RETRIES} intentos.",
            "Comprueba la conexion a internet y vuelve a intentarlo.",
            cause=last if isinstance(last, Exception) else None,
        )

    def _sleep_with_cancel(self, seconds: float) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self.cancel.is_set():
                raise _UserCancel("cancelled by user")
            time.sleep(min(0.2, end - time.monotonic()))

    def _run(self, cmd: list[str], *, label: str, kind: str) -> None:
        """Ejecuta un binario externo y clasifica el fallo segun ``kind``."""
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        except FileNotFoundError as exc:
            raise GrabError(
                "network",
                f"{label} no esta instalado o no esta en el PATH.",
                "Ejecuta `allatu preflight` para ver como instalarlo.",
                cause=exc,
            ) from exc
        except subprocess.TimeoutExpired as exc:
            raise GrabError(
                "manifest_change",
                f"{label} agoto el tiempo de espera.",
                "El archivo puede ser enorme o estar corrupto; prueba otra URL.",
                cause=exc,
            ) from exc
        if proc.returncode == 0:
            return
        if kind == "key":
            raise GrabError(
                "invalid_key",
                f"{label} fallo con codigo {proc.returncode}.",
                "La clave o el KID no son correctos (una clave invalida no se reintenta).",
            )
        low = (proc.stderr or "").lower()
        if "no space left" in low or "disk full" in low:
            raise GrabError(
                "disk",
                "El disco se lleno durante el proceso.",
                "Libera espacio en disco y vuelve a intentarlo.",
            )
        raise GrabError(
            "manifest_change",
            f"{label} fallo con codigo {proc.returncode}.",
            "El manifiesto puede haber cambiado; prueba con otra URL.",
        )

    def _step_decrypting(self) -> None:
        self._emit("decrypting")
        kid = self._default_kid
        if not kid and len(self._keys) == 1:
            kid = next(iter(self._keys))
        if not kid:
            raise GrabError(
                "invalid_key",
                "No hay un KID unico con el que descifrar.",
                "Indica el KID en Opciones avanzadas o usa un .wvd valido.",
            )
        key = self._keys.get(kid)
        if not key:
            raise GrabError(
                "invalid_key",
                f"No hay clave para el KID {kid}.",
                "Comprueba que el KID configurado coincide con el del manifiesto.",
            )
        self._decrypted = []
        for track in self._source_files:
            out = self._temp_path(track.stem + ".dec.mp4")
            self._run(
                ["mp4decrypt", "--key", f"{kid}:{key}", str(track), str(out)],
                label="mp4decrypt",
                kind="key",
            )
            self._decrypted.append(out)

    def _step_remuxing(self) -> None:
        self._emit("remuxing")
        out = self._temp_path("remuxed.mp4")
        inputs = self._decrypted or self._source_files
        if not inputs:
            raise GrabError(
                "manifest_change", "No hay pistas para remuxear.", "Revisa la URL del episodio."
            )
        cmd = ["ffmpeg", "-y"]
        for path in inputs:
            cmd += ["-i", str(path)]
        if len(inputs) > 1:
            cmd += ["-map", "0:v:0?", "-map", "1:a:0?"]
        cmd += ["-c", "copy", "-movflags", "+faststart", str(out)]
        self._run(cmd, label="ffmpeg", kind="media")
        self._remuxed = out

    def _step_verifying(self) -> None:
        self._emit("verifying")
        if self._remuxed is None:
            raise GrabError(
                "manifest_change", "No hay archivo que verificar.", "Revisa la URL del episodio."
            )
        cmd = [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_type",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1",
            str(self._remuxed),
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
            raise GrabError(
                "network",
                "No se pudo ejecutar ffprobe para verificar el resultado.",
                "Ejecuta `allatu preflight` para instalar ffmpeg/ffprobe.",
                cause=exc,
            ) from exc
        lines = (proc.stdout or "").splitlines()
        has_video = any("codec_type=video" in line for line in lines)
        duration = 0.0
        for line in lines:
            if line.startswith("duration="):
                try:
                    duration = float(line.split("=", 1)[1])
                except ValueError:
                    duration = 0.0
        if proc.returncode != 0 or not has_video or duration <= 0:
            raise GrabError(
                "manifest_change",
                "El archivo resultante no contiene un video valido con duracion.",
                "El manifiesto puede haber cambiado; prueba otra URL.",
            )
        self._publish_to_output()

    def _build_filename(self) -> str:
        assert self._episode is not None
        date = self._episode.date or "sin-fecha"
        slug = slugify(self._episode.title) or "episodio"
        template = self.settings.output_template or DEFAULT_TEMPLATE
        stem = template.replace("{date}", date).replace("{slug}", slug)
        stem = sanitize_filename(stem) or f"AllaTu_{date}_{slug}"
        return stem + ".mp4"

    def _publish_to_output(self) -> None:
        assert self._remuxed is not None
        output_dir = self.settings.output_dir
        output_dir.mkdir(parents=True, exist_ok=True)
        final = output_dir / self._build_filename()
        tmp = output_dir / (final.name + ".tmp")
        try:
            shutil.copyfile(self._remuxed, tmp)
            os.replace(tmp, final)
        except OSError as exc:
            raise GrabError(
                "disk",
                f"No se pudo escribir el archivo de salida: {exc}",
                "Libera espacio o revisa los permisos de la carpeta de salida.",
                cause=exc,
            ) from exc
        self._output = final


def grab(
    url: str,
    *,
    on_event: Callable[[dict[str, object]], None] | None = None,
    cancel: threading.Event | None = None,
    settings: Settings | None = None,
    client: httpx.Client | None = None,
    wvd_path: Path | None = None,
    license_url: str | None = None,
    license_headers: dict[str, str] | None = None,
    default_kid: str | None = None,
    pssh_override: str | None = None,
    key_override: dict[str, str] | None = None,
    max_height: int | None = None,
) -> GrabResult:
    """Punto de entrada sincrono de una tarea de descarga."""
    return GrabJob(
        url,
        on_event=on_event,
        cancel=cancel,
        settings=settings,
        client=client,
        wvd_path=wvd_path,
        license_url=license_url,
        license_headers=license_headers,
        default_kid=default_kid,
        pssh_override=pssh_override,
        key_override=key_override,
        max_height=max_height,
    ).run()
