"""Preflight de entorno: nunca lanza excepcion, devuelve hallazgos tipados."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class FindingLevel(str, Enum):
    OK = "ok"
    WARN = "warn"
    ERROR = "error"


# Comandos winget exactos (Windows) para instalar cada binario faltante.
WINGET_COMMANDS = {
    "ffmpeg": "winget install FFmpeg.FFmpeg",
    "ffprobe": "winget install FFmpeg.FFmpeg",
    "mp4decrypt": "winget install Bento4.Bento4",
}


@dataclass(frozen=True)
class Finding:
    """Un hallazgo del preflight."""

    level: FindingLevel
    code: str
    message: str
    detail: str = ""
    winget: str = ""

    def to_dict(self) -> dict[str, str]:
        return {
            "level": self.level.value,
            "code": self.code,
            "message": self.message,
            "detail": self.detail,
            "winget": self.winget,
        }


REQUIRED_BINARIES = ("ffmpeg", "ffprobe", "mp4decrypt")
_GB = 1024 ** 3


def _binary_version(name: str) -> str | None:
    """Devuelve la primera linea de ``name --version`` o None si no existe."""
    path = shutil.which(name)
    if path is None:
        return None
    try:
        out = subprocess.run(
            [path, "--version"],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    text = (out.stdout or out.stderr or "").strip()
    return text.splitlines()[0] if text else None


def _disk_free_gb(path: Path) -> float:
    try:
        usage = shutil.disk_usage(path if path.exists() else path.parent)
    except OSError:
        return -1.0
    return usage.free / _GB


def run_preflight(
    *,
    python_min: tuple[int, int] = (3, 12),
    wvd_path: Path | str | None = None,
    cookies_path: Path | str | None = None,
    output_dir: Path | str | None = None,
    min_free_space_gb: float = 2.0,
) -> list[Finding]:
    """Ejecuta el preflight y devuelve una lista de hallazgos (nunca raise)."""
    findings: list[Finding] = []

    # Python version
    py_version = sys.version_info[:2]
    if py_version >= python_min:
        findings.append(
            Finding(
                FindingLevel.OK,
                "python_version",
                f"Python {py_version[0]}.{py_version[1]} >= {python_min[0]}.{python_min[1]}",
            )
        )
    else:
        findings.append(
            Finding(
                FindingLevel.ERROR,
                "python_version",
                f"Python {py_version[0]}.{py_version[1]} < {python_min[0]}.{python_min[1]}",
                detail="Instala Python 3.12 o superior.",
            )
        )

    # Binarios externos
    for binary in REQUIRED_BINARIES:
        version = _binary_version(binary)
        if version is None:
            findings.append(
                Finding(
                    FindingLevel.ERROR,
                    f"binary_{binary}",
                    f"{binary} no encontrado en PATH",
                    detail=f"Instala {binary}.",
                    winget=WINGET_COMMANDS.get(binary, f"winget install {binary}"),
                )
            )
        else:
            findings.append(
                Finding(
                    FindingLevel.OK,
                    f"binary_{binary}",
                    f"{binary}: {version}",
                )
            )

    # .wvd legible
    if wvd_path is None:
        findings.append(
            Finding(FindingLevel.WARN, "wvd", "Ruta .wvd no configurada")
        )
    else:
        wp = Path(wvd_path)
        if not wp.exists():
            findings.append(
                Finding(
                    FindingLevel.ERROR,
                    "wvd",
                    f".wvd no encontrado: {wp}",
                    detail="Coloca el dispositivo Widevine (.wvd) y ajusta wvd_path.",
                )
            )
        elif not os.access(wp, os.R_OK):
            findings.append(
                Finding(
                    FindingLevel.ERROR,
                    "wvd",
                    f".wvd no legible: {wp}",
                    detail="Revisa permisos de lectura del archivo .wvd.",
                )
            )
        else:
            findings.append(
                Finding(FindingLevel.OK, "wvd", f".wvd legible: {wp}")
            )

    # Cookies
    if cookies_path is None:
        findings.append(
            Finding(FindingLevel.WARN, "cookies", "Ruta de cookies no configurada")
        )
    else:
        cp = Path(cookies_path)
        if not cp.exists():
            findings.append(
                Finding(
                    FindingLevel.WARN,
                    "cookies",
                    f"cookies.txt no encontrado: {cp}",
                    detail="Importa cookies con 'allatu cookies <path>'.",
                )
            )
        elif not os.access(cp, os.R_OK):
            findings.append(
                Finding(
                    FindingLevel.ERROR,
                    "cookies",
                    f"cookies.txt no legible: {cp}",
                    detail="Revisa permisos de lectura de cookies.txt.",
                )
            )
        else:
            findings.append(
                Finding(FindingLevel.OK, "cookies", f"cookies.txt presente: {cp}")
            )

    # Espacio en disco
    target = Path(output_dir) if output_dir else Path.cwd()
    free_gb = _disk_free_gb(target)
    if free_gb < 0:
        findings.append(
            Finding(
                FindingLevel.WARN,
                "disk_space",
                f"No se pudo medir espacio libre en {target}",
            )
        )
    elif free_gb < min_free_space_gb:
        findings.append(
            Finding(
                FindingLevel.ERROR,
                "disk_space",
                f"Espacio libre insuficiente: {free_gb:.2f} GB < {min_free_space_gb:.2f} GB",
                detail=f"Libera espacio en {target} antes de descargar.",
            )
        )
    else:
        findings.append(
            Finding(
                FindingLevel.OK,
                "disk_space",
                f"Espacio libre: {free_gb:.2f} GB (>= {min_free_space_gb:.2f} GB)",
            )
        )

    return findings
