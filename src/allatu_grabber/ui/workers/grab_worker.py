"""Worker thread que envuelve el core sin bloquear la GUI."""

from __future__ import annotations

import threading

from PySide6 import QtCore

from allatu_grabber.config import Settings
from allatu_grabber.exceptions import GrabError
from allatu_grabber.grab import GrabResult, grab


class GrabWorker(QtCore.QThread):
    event = QtCore.Signal(dict)
    finished_result = QtCore.Signal(object)  # GrabResult

    def __init__(
        self,
        url: str,
        *,
        settings: Settings,
        max_height: int | None = None,
        license_url: str | None = None,
        license_headers: dict[str, str] | None = None,
        default_kid: str | None = None,
        pssh: str | None = None,
        key_override: dict[str, str] | None = None,
        parent: QtCore.QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._url = url
        self._settings = settings
        self._max_height = max_height
        self._license_url = license_url
        self._license_headers = license_headers or {}
        self._default_kid = default_kid
        self._pssh = pssh
        self._key_override = key_override or {}
        self._cancel = threading.Event()

    def run(self) -> None:
        result: GrabResult
        try:
            result = grab(
                self._url,
                on_event=self.event.emit,
                cancel=self._cancel,
                settings=self._settings,
                max_height=self._max_height,
                license_url=self._license_url,
                license_headers=self._license_headers,
                default_kid=self._default_kid,
                pssh_override=self._pssh,
                key_override=self._key_override,
            )
        except GrabError as exc:
            result = GrabResult(state="failed", error=exc)
        except Exception as exc:  # noqa: BLE001
            result = GrabResult(
                state="failed",
                error=GrabError("network", str(exc), "Revisa el log y vuelve a intentarlo."),
            )
        self.finished_result.emit(result)

    def cancel(self) -> None:
        self._cancel.set()
