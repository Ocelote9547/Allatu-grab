"""QThread worker that wraps the synchronous core ``grab``.

The core is never blocked: this worker runs ``grab`` off the GUI thread and
marshals every ``on_event`` dict to the GUI thread through Qt signals.
"""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from allatu_grabber.config import AppSettings
from allatu_grabber.grab import GrabResult, grab


class GrabWorker(QThread):
    """Runs a single download job in a background thread."""

    state_changed = Signal(str, dict)
    progress = Signal(str, float, dict)
    error = Signal(dict)
    finished = Signal(object)  # GrabResult

    def __init__(
        self,
        url: str,
        output_dir: Path | str,
        *,
        settings: AppSettings | None = None,
        cookies_path: Path | str | None = None,
        wvd_path: Path | str | None = None,
        license_url: str | None = None,
        kid: str | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.url = url
        self.output_dir = output_dir
        self.settings = settings or AppSettings()
        self.cookies_path = cookies_path
        self.wvd_path = wvd_path
        self.license_url = license_url
        self.kid = kid
        self._cancel = threading.Event()
        self._result: GrabResult | None = None

    # ------------------------------------------------------------------ API
    def cancel(self) -> None:
        self._cancel.set()

    def result(self) -> GrabResult | None:
        return self._result

    # ------------------------------------------------------------------ QThread
    def run(self) -> None:
        def on_event(event: dict) -> None:
            kind = event.get("event", "")
            if kind == "state_change":
                self.state_changed.emit(event.get("state", ""), event)
            elif kind == "progress":
                self.progress.emit(
                    event.get("message", ""),
                    event.get("percent"),
                    event,
                )
            elif kind == "error":
                self.error.emit(event)

        try:
            self._result = grab(
                self.url,
                self.output_dir,
                settings=self.settings,
                cookies_path=self.cookies_path,
                wvd_path=self.wvd_path,
                license_url=self.license_url,
                kid=self.kid,
                on_event=on_event,
                cancel_event=self._cancel,
            )
        finally:
            self.finished.emit(self._result)
