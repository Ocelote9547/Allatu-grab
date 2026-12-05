"""Worker threads wrapping the headless core without blocking the GUI."""

from __future__ import annotations

import threading

from PySide6 import QtCore

from allatu_grabber.config import Settings
from allatu_grabber.exceptions import GrabError
from allatu_grabber.grab import GrabResult, grab


class GrabWorker(QtCore.QThread):
    """Runs a single grab job on a background thread.

    Events from the core ``on_event`` callback are re-emitted through the
    ``event`` signal so they are marshalled to the GUI thread (queued
    connection). Cancellation is driven by ``cancel_event``.
    """

    started = QtCore.Signal()
    event = QtCore.Signal(dict[str, object])
    finished = QtCore.Signal(object)  # GrabResult

    def __init__(
        self,
        url: str,
        *,
        settings: Settings | None = None,
        cancel_event: threading.Event | None = None,
        license_url: str | None = None,
        default_kid: str | None = None,
        key_override: dict[str, str] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._url = url
        self._settings = settings
        self._cancel_event = cancel_event or threading.Event()
        self._license_url = license_url
        self._default_kid = default_kid
        self._key_override = key_override or {}
        self._result: GrabResult | None = None

    # ------------------------------------------------------------------ run
    def run(self) -> None:
        self.started.emit()

        def on_event(evt: dict[str, object]) -> None:
            # Marshal to GUI thread via a queued emission.
            self.event.emit(evt)

        try:
            self._result = grab(
                self._url,
                on_event=on_event,
                cancel=self._cancel_event,
                settings=self._settings,
                license_url=self._license_url,
                default_kid=self._default_kid,
                key_override=self._key_override,
            )
        except GrabError as exc:  # pragma: no cover - core classifies internally
            self._result = GrabResult(state="failed", error=exc)
        except Exception as exc:  # noqa: BLE001
            self._result = GrabResult(
                state="failed",
                error=GrabError("network", str(exc), "Revisa el archivo de log y vuelve a intentarlo."),
            )
        finally:
            self.finished.emit(self._result)

    def cancel(self) -> None:
        self._cancel_event.set()
