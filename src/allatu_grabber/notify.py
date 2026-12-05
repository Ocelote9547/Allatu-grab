"""Notificaciones: toast de Windows (winotify) y webhook opcional."""

from __future__ import annotations

import tempfile
from pathlib import Path

import httpx

try:
    from winotify import Notification  # type: ignore[import-untyped]
except Exception:  # pragma: no cover - solo Windows
    Notification = None  # type: ignore[assignment,misc]


def cache_icon(url: str | None, timeout: float = 8.0) -> str | None:
    """Descarga una miniatura a un archivo temporal. winotify necesita ruta local."""
    if not url:
        return None
    try:
        response = httpx.get(url, timeout=timeout, follow_redirects=True)
        response.raise_for_status()
    except (httpx.HTTPError, OSError):
        return None
    suffix = Path(url.split("?")[0]).suffix or ".jpg"
    target = Path(tempfile.gettempdir()) / "allatu-grabber-icons"
    target.mkdir(parents=True, exist_ok=True)
    path = target / f"{abs(hash(url))}{suffix}"
    try:
        path.write_bytes(response.content)
    except OSError:
        return None
    return str(path)


def send_toast(
    title: str,
    message: str,
    icon: str | None = None,
    launch_url: str | None = None,
) -> bool:
    """Muestra un toast con miniatura y accion. Nunca lanza."""
    if Notification is None:
        return False
    try:
        toast = Notification(app_id="Allatu Grabber", title=title, msg=message, icon=icon)
        if launch_url:
            toast.add_actions(label="Abrir episodio", launch=launch_url)
        toast.show()
        return True
    except Exception:  # noqa: BLE001 - winotify falla de formas variadas
        return False


def send_webhook(url: str, payload: dict[str, object], timeout: float = 10.0) -> bool:
    if not url:
        return False
    try:
        return httpx.post(url, json=payload, timeout=timeout).is_success
    except httpx.RequestError:
        return False
