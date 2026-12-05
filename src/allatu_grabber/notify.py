"""Notificaciones: toast de Windows (winotify) y webhook opcional."""

from __future__ import annotations

import httpx

try:
    from winotify import Notification  # type: ignore[import-untyped]
except Exception:  # pragma: no cover - winotify solo tiene sentido en Windows
    Notification = None


def send_toast(
    title: str,
    message: str,
    icon: str | None = None,
    launch_url: str | None = None,
) -> bool:
    """Muestra un toast con miniatura y acción de abrir episodio. Nunca lanza."""
    if Notification is None:
        return False
    try:
        toast = Notification(app_id="Allatu Grabber", title=title, msg=message, icon=icon)
        if launch_url:
            toast.add_actions(label="Abrir episodio", launch=launch_url)
        toast.show()
        return True
    except Exception:
        return False


def send_webhook(url: str, payload: dict[str, object], timeout: float = 10.0) -> bool:
    """POST JSON a un webhook. Devuelve True si respondió con éxito."""
    try:
        response = httpx.post(url, json=payload, timeout=timeout)
        return response.is_success
    except httpx.RequestError:
        return False
