"""Preflight del entorno.

Nunca lanza excepciones: devuelve una lista de hallazgos tipificados. Un
hallazgo con status ``error`` hace que ``preflight`` termine con código no
cero.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from .config import config_dir, config_path, cookies_path, wvd_path

MIN_PYTHON: Final[tuple[int, int]] = (3, 12)
FREE_SPACE_MIN_BYTES: Final = 2 * 1024**3  # 2 GiB

# Comandos winget exactos para instalar cada binario faltante.
BINARY_WINGET_FIX: Final[dict[str, str]] = {
    "ffmpeg": "winget install ffmpeg",
    "ffprobe": "winget install ffmpeg",  # ffprobe se instala junto con ffmpeg
    "mp4decrypt": "winget install -e --id AxiomaticSystems.Bento4",
}


@dataclass(frozen=True)
class Finding:
    component: str
    status: str  # "ok" | "warn" | "error" | "info"
    message: str
    detail: str | None = None
    fix: str | None = None


def _binary_status(name: str) -> tuple[bool, str | None]:
    executable = shutil.which(name)
    if executable is None:
        return False, None
    try:
        result = subprocess.run([executable, "--version"], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return True, None
    version = ""
    if result.returncode == 0:
        text = (result.stdout or result.stderr or "").strip()
        version = text.splitlines()[0] if text else "ok"
    return True, version or None


def _free_bytes(path: Path) -> int:
    try:
        return shutil.disk_usage(path).free
    except OSError:
        return 0


def preflight() -> list[Finding]:
    findings: list[Finding] = []
    findings.append(_python_finding())
    findings.extend(_binary_findings())
    findings.append(_wvd_finding())
    findings.append(_cookies_finding())
    findings.append(_config_finding())
    findings.append(_disk_finding())
    return findings


def _python_finding() -> Finding:
    if sys.version_info >= MIN_PYTHON:
        return Finding("python", "ok", f"Python {sys.version.splitlines()[0]}")
    return Finding(
        "python",
        "error",
        f"Python {sys.version.splitlines()[0]} demasiado antiguo; se requiere >={'.'.join(map(str, MIN_PYTHON))}",
        fix="Actualiza Python a 3.12 o superior.",
    )


def _binary_findings() -> list[Finding]:
    findings: list[Finding] = []
    for name, fix in BINARY_WINGET_FIX.items():
        ok, detail = _binary_status(name)
        if ok:
            findings.append(Finding(name, "ok", f"{name} disponible", detail=detail))
        else:
            findings.append(Finding(name, "error", f"Binario no encontrado: {name}", fix=fix))
    return findings


def _wvd_finding() -> Finding:
    wvd = wvd_path()
    if wvd.is_file():
        try:
            with wvd.open("rb"):
                pass
        except OSError as exc:
            return Finding(
                "wvd",
                "error",
                f".wvd no legible: {wvd}",
                detail=str(exc),
                fix="Coloca un device.wvd válido en el directorio de configuración.",
            )
        return Finding("wvd", "ok", f".wvd legible: {wvd}")
    return Finding(
        "wvd",
        "warn",
        f".wvd no encontrado: {wvd} (se requiere para Widevine)",
        fix="Coloca tu device.wvd en el directorio de configuración.",
    )


def _cookies_finding() -> Finding:
    cp = cookies_path()
    if cp.is_file():
        return Finding("cookies", "ok", f"Cookies presentes: {cp}")
    return Finding(
        "cookies",
        "warn",
        f"Cookies no encontradas: {cp}",
        fix="Ejecuta `allatu cookies <ruta>` para importar un archivo cookies.txt (formato Netscape).",
    )


def _config_finding() -> Finding:
    cfg = config_path()
    if cfg.is_file():
        return Finding("config", "ok", f"Configuración presente: {cfg}")
    return Finding(
        "config",
        "info",
        f"Configuración no encontrada: {cfg} (se usarán valores por defecto)",
    )


def _disk_finding() -> Finding:
    free = _free_bytes(config_dir())
    if free < FREE_SPACE_MIN_BYTES:
        return Finding(
            "disk",
            "error",
            f"Menos de 2 GB libres en {config_dir()}",
            detail=f"{free // (1024**3)} GB libres",
            fix="Libera espacio en disco.",
        )
    return Finding("disk", "ok", f"{free // (1024**3)} GB libres en {config_dir()}")


def has_errors(findings: list[Finding]) -> bool:
    return any(f.status == "error" for f in findings)


def summary(findings: list[Finding]) -> tuple[int, int, int, int]:
    ok = sum(1 for f in findings if f.status == "ok")
    warn = sum(1 for f in findings if f.status == "warn")
    error = sum(1 for f in findings if f.status == "error")
    info = sum(1 for f in findings if f.status == "info")
    return ok, warn, error, info
