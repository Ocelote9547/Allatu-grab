"""Preflight del entorno. Nunca lanza: devuelve hallazgos tipificados."""

from __future__ import annotations

import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from .config import MIN_FREE_BYTES, Settings, config_dir, config_path

MIN_PYTHON: Final[tuple[int, int]] = (3, 12)

BINARY_WINGET_FIX: Final[dict[str, str]] = {
    "ffmpeg": "winget install -e --id Gyan.FFmpeg",
    "ffprobe": "winget install -e --id Gyan.FFmpeg",
    "mp4decrypt": "winget install -e --id AxiomaticSystems.Bento4",
}


@dataclass(frozen=True)
class Finding:
    component: str
    status: str  # ok | warn | error | info
    message: str
    detail: str | None = None
    fix: str | None = None


def _binary_finding(name: str, fix: str) -> Finding:
    executable = shutil.which(name)
    if executable is None:
        return Finding(name, "error", f"Binario no encontrado: {name}", fix=fix)
    try:
        result = subprocess.run(
            [executable, "-version"], capture_output=True, text=True, timeout=15
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return Finding(
            name, "warn", f"{name} presente pero no ejecutable", detail=str(exc), fix=fix
        )
    if result.returncode != 0:
        return Finding(
            name,
            "warn",
            f"{name} devolvio codigo {result.returncode}",
            detail=(result.stderr or "").strip()[:200] or None,
            fix=fix,
        )
    first = (result.stdout or result.stderr or "").strip().splitlines()
    return Finding(name, "ok", f"{name} disponible", detail=first[0][:120] if first else None)


def _python_finding() -> Finding:
    version = sys.version.splitlines()[0]
    if sys.version_info >= MIN_PYTHON:
        return Finding("python", "ok", f"Python {version}")
    return Finding(
        "python",
        "error",
        f"Python {version} demasiado antiguo (se requiere >=3.12)",
        fix="Actualiza Python a 3.12 o superior.",
    )


def _path_finding(component: str, path: Path, status_if_missing: str, fix: str) -> Finding:
    if not path.is_file():
        return Finding(component, status_if_missing, f"No encontrado: {path}", fix=fix)
    try:
        with path.open("rb"):
            pass
    except OSError as exc:
        return Finding(component, "error", f"No legible: {path}", detail=str(exc), fix=fix)
    return Finding(component, "ok", f"Presente: {path}")


def preflight(settings: Settings | None = None) -> list[Finding]:
    settings = settings or Settings.load()
    findings = [_python_finding()]
    findings += [_binary_finding(name, fix) for name, fix in BINARY_WINGET_FIX.items()]
    findings.append(
        _path_finding(
            "wvd",
            settings.wvd_path,
            "warn",
            "Coloca un device.wvd valido en la ruta configurada.",
        )
    )
    findings.append(
        _path_finding(
            "cookies",
            settings.cookies_path,
            "warn",
            "Importa un cookies.txt (formato Netscape) desde Ajustes.",
        )
    )
    findings.append(
        Finding("config", "info" if not config_path().is_file() else "ok", f"Config: {config_path()}")
    )
    try:
        free = shutil.disk_usage(settings.output_dir).free
    except OSError:
        free = shutil.disk_usage(config_dir()).free
    if free < MIN_FREE_BYTES:
        findings.append(
            Finding(
                "disk",
                "error",
                f"Menos de 2 GB libres en {settings.output_dir}",
                detail=f"{free // (1024**3)} GB",
                fix="Libera espacio en disco.",
            )
        )
    else:
        findings.append(Finding("disk", "ok", f"{free // (1024**3)} GB libres"))
    return findings


def has_errors(findings: list[Finding]) -> bool:
    return any(f.status == "error" for f in findings)


def summary(findings: list[Finding]) -> tuple[int, int, int, int]:
    counts = {status: sum(1 for f in findings if f.status == status) for status in
              ("ok", "warn", "error", "info")}
    return counts["ok"], counts["warn"], counts["error"], counts["info"]
