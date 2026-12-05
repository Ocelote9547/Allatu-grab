"""Máquina de estado de la tarea de descarga (grab).

Estados: queued -> resolving -> downloading -> keys -> decrypting -> remuxing ->
verifying -> done  |  failed  |  cancelled.

Todo es síncrono; el progreso se reporta a través de ``on_event(dict)`` y la
cancelación se impulsa con ``threading.Event`` (comprobada entre pasos y
dentro de los progress hooks de yt-dlp).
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

from .config import Settings
from .env import FREE_SPACE_MIN_BYTES
from .exceptions import GrabError
from .listing import Episode
from .match import normalize
from .mediaset import ALLOWED_HOSTS, LICENSE_ENDPOINT
from .net import build_client

_DONE = "done"
_FAILED = "failed"
_CANCELLED = "cancelled"
_MAX_RETRIES = 3


class _UserCancel(Exception):
    """Se lanza internamente cuando el usuario cancela; se convierte en GrabError(code=cancelled)."""


@dataclass
class GrabResult:
    state: str
    output_path: Path | None = None
    error: GrabError | None = None
    events: list[dict[str, object]] = field(default_factory=list)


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
        default_kid: str | None = None,
        key_override: dict[str, str] | None = None,
    ) -> None:
        self.url = url
        self.on_event = on_event
        self.cancel = cancel or threading.Event()
        self.settings = settings or Settings.load()
        self.client = client or build_client(self.settings.cookies_path)
        self.wvd_path = wvd_path or self.settings.wvd_path
        self.license_url = license_url
        self.default_kid = default_kid
        self.key_override = {str(k).replace("-", "").lower(): str(v) for k, v in (key_override or {}).items()}
        self._temp_dir: Path | None = None
        self._state: str = "queued"
        self._output: Path | None = None
        self._error: GrabError | None = None
        self._info: dict[str, object] = {}
        self._drm: bool = False
        self._manifest_url: str | None = None
        self._mpd_default_kid: str | None = None
        self._mpd_pssh: str | None = None
        self._mpd_license_url: str | None = None
        self._episode: Episode | None = None
        self._source_files: list[Path] = []
        self._decrypted: list[Path] = []
        self._remuxed: Path | None = None
        self._keys: dict[str, str] = {}
        self._license_url_resolved: str | None = None
        self._default_kid: str | None = None
        self._cookiefile: Path | None = self.settings.cookies_path if self.settings.cookies_path.is_file() else None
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
                "Vuelve a lanzar `allatu grab <url>` cuando quieras continuar.",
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
            self._emit("done", output_path=str(self._output) if self._output else None)
        except GrabError as exc:
            self._error = exc
            self._result.error = exc
            terminal = _CANCELLED if exc.code == "cancelled" else _FAILED
            self._state = terminal
            self._emit(terminal, code=exc.code, message=exc.user_message, fix=exc.fix)
        except Exception as exc:  # convierte fallos inesperados en un error clasificado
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
        host = urlparse(self.url).hostname or ""
        if not self._host_allowed(host):
            raise GrabError(
                "network",
                f"Host no soportado: {host or '(desconocido)'}",
                "Usa una URL de Mediaset Infinity (mediaset.es o mitele.es).",
            )
        ydl_opts: dict[str, object] = {"quiet": True, "no_warnings": True, "extract_flat": False}
        if self._cookiefile is not None:
            ydl_opts["cookiefile"] = str(self._cookiefile)
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=False)
        except DownloadError as exc:
            raise self._classify_ydl_error(exc, "resolviendo") from exc
        if not info:
            raise GrabError("manifest_change", "No se pudo resolver la página del episodio.", "Comprueba que la URL sea válida y pública.")
        self._info = cast("dict[str, object]", info or {})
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
        return host in ALLOWED_HOSTS or host.endswith((".mediaset.es", ".mitele.es"))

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
        if "geo" in message:
            code, user, fix = (
                "geo_block",
                "El contenido no está disponible en tu región.",
                "Usa una VPN o revisa el país de la cuenta de Mediaset.",
            )
        elif any(token in message for token in ("401", "403", "sign in", "inicia sesión", "premium", "suscrip")):
            code, user, fix = (
                "session_expired",
                "Sesión expirada o sin permiso para ver el contenido.",
                "Vuelve a importar las cookies con `allatu cookies <ruta>`.",
            )
        else:
            code, user, fix = (
                "network",
                f"Error de red resolviendo {label}.",
                "Comprueba la conexión a internet y vuelve a intentarlo.",
            )
        return GrabError(code, user, fix, cause=exc)

    def _step_downloading(self) -> None:
        self._emit("downloading", url=self.url, drm=self._drm)
        self._temp_dir = Path(tempfile.gettempdir()) / "allatu-grabber" / uuid.uuid4().hex
        self._temp_dir.mkdir(parents=True, exist_ok=True)
        if not self._drm:
            out = self._temp_path("source.mp4")
            self._ydl_download(self.url, out)
            self._source_files = [out]
            return
        formats = cast("list[dict[str, object]]", self._info.get("formats") or [])
        video = self._pick_track(formats, want_video=True, want_audio=False)
        audio = self._pick_track(formats, want_video=False, want_audio=True)
        if video is None or audio is None:
            raise GrabError(
                "manifest_change",
                "No se encontraron pistas protegidas (video y audio) en el manifiesto.",
                "El manifiesto puede haber cambiado; revisa la URL.",
            )
        vpath = self._temp_path("track_video.enc")
        apath = self._temp_path("track_audio.enc")
        video_fid = cast(str, video["format_id"])
        audio_fid = cast(str, audio["format_id"])
        self._ydl_download(video_fid, vpath, format_id=video_fid)
        self._ydl_download(audio_fid, apath, format_id=audio_fid)
        self._source_files = [vpath, apath]

    def _pick_track(
        self,
        formats: list[dict[str, object]],
        *,
        want_video: bool,
        want_audio: bool,
    ) -> dict[str, object] | None:
        candidates: list[dict[str, object]] = []
        for f in formats:
            if not isinstance(f, dict):
                continue
            if not f.get("protection"):
                continue
            vcodec = f.get("vcodec") or "none"
            acodec = f.get("acodec") or "none"
            is_video = vcodec != "none"
            is_audio = acodec != "none"
            if want_video and not want_audio and is_video and not is_audio:
                candidates.append(f)
            elif want_audio and not want_video and is_audio and not is_video:
                candidates.append(f)
        if not candidates:
            return None

        def key(f: dict[str, object]) -> tuple[object, ...]:
            return (f.get("height") or 0, f.get("tbr") or 0, f.get("filesize") or 0)

        return max(candidates, key=key)

    def _ydl_download(self, selector: str, output: Path, *, format_id: str | None = None) -> None:
        opts: dict[str, object] = {
            "quiet": True,
            "no_warnings": True,
            "outtmpl": str(output),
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
                ydl.download([selector])
        except _UserCancel:
            raise GrabError(
                "cancelled",
                "Descarga cancelada por el usuario.",
                "Vuelve a lanzar `allatu grab <url>` cuando quieras continuar.",
            ) from None
        except DownloadError as exc:
            raise self._classify_ydl_error(exc, "descargando") from exc

    def _progress_hook(self, d: dict[str, object]) -> None:
        if d.get("status") == "error":
            return
        if self.cancel.is_set():
            raise _UserCancel("cancelled by user")

    def _step_keys(self) -> None:
        self._emit("keys")
        self._load_mpd()
        license_url = self.license_url or self._mpd_license_url or LICENSE_ENDPOINT
        pssh = self._mpd_pssh
        default_kid_raw = self.default_kid or self._mpd_default_kid
        self._default_kid = default_kid_raw.replace("-", "").lower() if default_kid_raw else None
        keys: dict[str, str] = {str(k): str(v) for k, v in self.key_override.items()}
        if not keys and self.wvd_path.is_file() and pssh:
            keys = cast(
                "dict[str, str]",
                self._retry(
                    lambda: self._acquire_keys_via_pywidevine(license_url, pssh),
                    label="licencia Widevine",
                ),
            )
        if not keys:
            raise GrabError(
                "invalid_key",
                "No se pudieron obtener las claves de descifrado.",
                "Consigue un device.wvd válido o configura claves explícitas (no se reintenta una clave inválida).",
            )
        self._keys = {str(k).replace("-", "").lower(): str(v) for k, v in keys.items()}
        self._license_url_resolved = license_url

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
                    "Sesión expirada o sin autorización para acceder al manifiesto.",
                    "Vuelve a importar las cookies con `allatu cookies <ruta>`.",
                ) from exc
            raise GrabError(
                "network",
                f"Fallo HTTP {exc.response.status_code} descargando el manifiesto MPD.",
                "Comprueba la conexión y la URL del episodio.",
            ) from exc
        except httpx.RequestError as exc:
            raise GrabError(
                "network",
                "No se pudo conectar para descargar el manifiesto MPD.",
                "Comprueba la conexión a internet.",
            ) from exc
        self._parse_mpd_xml(response.text)

    def _parse_mpd_xml(self, xml_text: str) -> None:
        import xml.etree.ElementTree as ET

        root = ET.fromstring(xml_text)

        def local_tag(elem: object) -> str:
            tag = str(elem.tag)  # type: ignore[attr-defined]
            return tag.rsplit("}", 1)[-1] if "}" in tag else tag

        # default_KID puede ir en la raíz o en los AdaptationSet/ContentProtection.
        for elem in root.iter():
            tag = local_tag(elem)
            if tag in ("MPD", "AdaptationSet", "ContentProtection"):
                kid = elem.get("default_KID")
                if kid and not self._mpd_default_kid:
                    self._mpd_default_kid = kid.strip()
            if tag == "ContentProtection":
                scheme = elem.get("schemeIdUri", "")
                if "edef8ba9" not in scheme:
                    continue
                for child in elem:
                    if local_tag(child) == "LicenseService":
                        url = (child.text or child.get("url") or "").strip()
                        if url and not self._mpd_license_url:
                            self._mpd_license_url = url
                    if local_tag(child) == "pssh":
                        self._mpd_pssh = (child.text or "").strip()

    def _acquire_keys_via_pywidevine(self, license_url: str, pssh: str) -> dict[str, str]:
        try:
            from pywidevine.cdm import Cdm
            from pywidevine.device import Device
            from pywidevine.exceptions import InvalidInitData, InvalidLicenseType
            from pywidevine.pssh import PSSH
        except ImportError:
            return {}
        try:
            device = Device.load(self.wvd_path)
            cdm = Cdm.from_device(device)
        except (OSError, ValueError, Exception):
            return {}
        session_id = cdm.open()
        try:
            try:
                challenge = cdm.get_license_challenge(session_id, PSSH(pssh), license_type="STREAMING")
            except (InvalidInitData, InvalidLicenseType):
                return {}
            # Los errores de red aquí se dejan propagar para que _retry los gestione.
            response = self.client.post(license_url, content=challenge, timeout=30.0)
            response.raise_for_status()
            try:
                cdm.parse_license(session_id, response.content)
            except Exception:
                return {}
            keys: dict[str, str] = {}
            for key in cdm.get_keys(session_id, "CONTENT"):
                keys[str(key.kid.hex)] = str(key.key.hex())
            return keys
        finally:
            try:
                cdm.close(session_id)
            except Exception:
                pass

    def _retry(self, func: Callable[[], object], *, label: str) -> object:
        delay = 1.0
        last: BaseException | None = None
        for attempt in range(1, _MAX_RETRIES + 1):
            self._check_cancel()
            try:
                return func()
            except GrabError:
                raise
            except _UserCancel:
                raise
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code in (401, 403):
                    raise GrabError(
                        "session_expired",
                        "Sesión expirada o sin autorización para la licencia Widevine.",
                        "Vuelve a importar las cookies con `allatu cookies <ruta>`.",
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
        assert last is not None
        raise GrabError(
            "network",
            f"Fallo de red en {label} tras {_MAX_RETRIES} intentos.",
            "Comprueba la conexión a internet y vuelve a intentarlo.",
            cause=last if isinstance(last, Exception) else None,
        )

    def _sleep_with_cancel(self, seconds: float) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self.cancel.is_set():
                raise _UserCancel("cancelled by user")
            time.sleep(min(0.2, end - time.monotonic()))

    def _run(self, cmd: list[str], *, label: str, invalid_on_fail: bool = False) -> None:
        """Ejecuta un comando externo y clasifica el fallo si no tiene éxito."""
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
            if invalid_on_fail:
                raise GrabError(
                    "invalid_key",
                    f"{label} falló: no se encontró el ejecutable o agotó el tiempo de espera.",
                    "Ejecuta `allatu preflight` para instalar las herramientas necesarias.",
                    cause=exc,
                ) from exc
            raise GrabError(
                "network",
                f"{label} falló: error de ejecución.",
                "Comprueba la instalación de las herramientas y vuelve a intentarlo.",
                cause=exc,
            ) from exc
        if proc.returncode != 0:
            if invalid_on_fail:
                raise GrabError(
                    "invalid_key",
                    f"{label} falló con código {proc.returncode}.",
                    "La clave o el KID pueden ser incorrectos (no se reintenta una clave inválida).",
                )
            raise GrabError(
                "manifest_change",
                f"{label} falló con código {proc.returncode}.",
                "El manifiesto puede haber cambiado; prueba con otra URL.",
            )

    def _step_decrypting(self) -> None:
        self._emit("decrypting")
        kid = self._default_kid
        if not kid and self._keys:
            kid = next(iter(self._keys))
        if not kid:
            raise GrabError(
                "invalid_key",
                "No hay KID disponible para descifrar.",
                "Configura el KID explícito o un device.wvd válido (no se reintenta una clave inválida).",
            )
        self._decrypted = []
        for track in self._source_files:
            out = self._temp_path(track.stem + ".dec.mp4")
            key = self._keys.get(kid)
            if not key and self._keys:
                key = next(iter(self._keys.values()))
            if not key:
                raise GrabError(
                    "invalid_key",
                    f"No hay clave para el KID {kid}.",
                    "Configura la clave explícita correspondiente al KID del manifiesto (no se reintenta una clave inválida).",
                )
            cmd = ["mp4decrypt", "--key", f"{kid}:{key}", str(track), str(out)]
            self._run(cmd, label="mp4decrypt", invalid_on_fail=True)
            self._decrypted.append(out)

    def _step_remuxing(self) -> None:
        self._emit("remuxing")
        out = self._temp_path("remuxed.mp4")
        inputs = self._decrypted or self._source_files
        if not inputs:
            raise GrabError("manifest_change", "No hay pistas para remuxear.", "El manifiesto puede haber cambiado.")
        if len(inputs) == 1:
            cmd = ["ffmpeg", "-y", "-i", str(inputs[0]), "-c", "copy", "-movflags", "+faststart", str(out)]
        else:
            cmd = [
                "ffmpeg",
                "-y",
                "-i",
                str(inputs[0]),
                "-i",
                str(inputs[1]),
                "-map",
                "0:v:0?",
                "-map",
                "1:a:0?",
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                str(out),
            ]
        self._run(cmd, label="ffmpeg")
        self._remuxed = out

    def _step_verifying(self) -> None:
        self._emit("verifying")
        if self._remuxed is None:
            raise GrabError("manifest_change", "No hay archivo remuxeado para verificar.", "El manifiesto puede haber cambiado.")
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
        if proc.returncode != 0:
            raise GrabError(
                "manifest_change",
                "El archivo resultante no superó la verificación de ffprobe.",
                "El archivo puede estar corrupto; prueba con otra URL.",
            )
        text = proc.stdout or ""
        has_video = any("codec_type=video" in line for line in text.splitlines())
        duration: float | None = None
        for line in text.splitlines():
            if line.startswith("duration="):
                try:
                    duration = float(line.split("=", 1)[1])
                except ValueError:
                    duration = None
        if not has_video or duration is None or duration <= 0:
            raise GrabError(
                "manifest_change",
                "El resultado no contiene un flujo de vídeo válido con duración.",
                "El manifiesto puede haber cambiado; prueba otra URL.",
            )
        self._publish_to_output()
        self._emit("done", output_path=str(self._output) if self._output else None)

    def _publish_to_output(self) -> None:
        assert self._remuxed is not None and self._episode is not None
        output_dir = self.settings.output_dir
        output_dir.mkdir(parents=True, exist_ok=True)
        try:
            free = shutil.disk_usage(output_dir).free
        except OSError:
            free = 0
        if free < FREE_SPACE_MIN_BYTES:
            raise GrabError(
                "disk",
                f"Menos de 2 GB libres en {output_dir}.",
                "Libera espacio en disco y vuelve a intentarlo.",
            )
        date = self._episode.date or "sin-fecha"
        slug = _slugify(self._episode.title) or "episodio"
        filename = f"AllaTu_{date}_{slug}.mp4"
        final = output_dir / filename
        tmp = output_dir / (filename + ".tmp")
        try:
            shutil.copyfile(self._remuxed, tmp)
            os.replace(tmp, final)
        except OSError as exc:
            raise GrabError(
                "disk",
                f"No se pudo escribir el archivo de salida: {exc}",
                "Libera espacio en disco o comprueba los permisos de la carpeta de salida.",
                cause=exc,
            ) from exc
        self._output = final


def _slugify(text: str) -> str:
    text = normalize(text)
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    text = re.sub(r"[\s_-]+", "_", text).strip("_")
    return text[:80]


def grab(
    url: str,
    *,
    on_event: Callable[[dict[str, object]], None] | None = None,
    cancel: threading.Event | None = None,
    settings: Settings | None = None,
    client: httpx.Client | None = None,
    wvd_path: Path | None = None,
    license_url: str | None = None,
    default_kid: str | None = None,
    key_override: dict[str, str] | None = None,
) -> GrabResult:
    """Punto de entrada síncrono de una tarea de descarga."""
    job = GrabJob(
        url,
        on_event=on_event,
        cancel=cancel,
        settings=settings,
        client=client,
        wvd_path=wvd_path,
        license_url=license_url,
        default_kid=default_kid,
        key_override=key_override,
    )
    return job.run()
