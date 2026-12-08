"""Notificaciones: toast de Windows (winotify) y webhook opcional.

winotify solo funciona en Windows; en otros sistemas (o si no esta instalado)
se degrade silenciosamente para que el paquete importe y funcione en Linux.
"""

from __future__ import annotations

from typing import Any, Optional

import httpx


class Notifier:
    def __init__(
        self,
        *,
        app_id: str = "Allatu Grabber",
        webhook_url: Optional[str] = None,
    ) -> None:
        self.app_id = app_id
        self.webhook_url = webhook_url
        self._toast = self._load_toast()

    def _load_toast(self) -> Optional[Any]:
        try:
            from winotify import Notification  # type: ignore
        except Exception:
            return None
        return Notification

    def toast(
        self,
        *,
        title: str,
        message: str,
        image: Optional[str] = None,
        on_click: Optional[str] = None,
        label_abrir: str = "Abrir",
        label_descartar: str = "Descartar",
    ) -> None:
        """Muestra un toast con miniatura y acciones (si winotify esta disponible)."""
        if self._toast is None:
            return
        try:
            toast = self._toast(
                app_id=self.app_id,
                title=title,
                msg=message,
                icon=image,
            )
            if on_click:
                toast.add_actions(label=label_abrir, launch=on_click)
            toast.show()
        except Exception:
            # El toast nunca debe fallar la aplicacion.
            pass

    def webhook(self, payload: dict[str, Any]) -> None:
        """POST opcional con JSON payload al webhook configurado."""
        if not self.webhook_url:
            return
        try:
            with httpx.Client(timeout=10.0) as client:
                client.post(self.webhook_url, json=payload)
        except Exception:
            pass

    def notify_match(
        self,
        *,
        title: str,
        episode_date: str,
        guid: str,
        thumbnail: Optional[str] = None,
        episode_url: Optional[str] = None,
    ) -> None:
        payload: dict[str, Any] = {
            "event": "match",
            "title": title,
            "date": episode_date,
            "guid": guid,
            "url": episode_url,
        }
        self.toast(
            title="Match: " + title,
            message=f"{episode_date} - {guid}",
            image=thumbnail,
            on_click=episode_url or "",
        )
        self.webhook(payload)
