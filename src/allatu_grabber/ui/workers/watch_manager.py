"""Watch manager: lifecycle + event marshalling for the core Watcher."""

from __future__ import annotations

import threading

from PySide6 import QtCore

from allatu_grabber.config import Settings
from allatu_grabber.listing import Episode
from allatu_grabber.net import build_client
from allatu_grabber.watcher import Watcher


class WatchManager(QtCore.QObject):
    """Starts/stops the core Watcher and re-emits its events on the GUI thread."""

    started = QtCore.Signal()
    stopped = QtCore.Signal()
    match = QtCore.Signal(object)  # Episode
    session_expired = QtCore.Signal(dict[str, object])
    error = QtCore.Signal(dict[str, object])

    def __init__(self, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._client = build_client(settings.cookies_path)
        _watcher = Watcher(settings=settings, client=self._client, on_event=self._on_core_event)
        self._watcher = _watcher
        self._armed = False
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ public
    def is_armed(self) -> bool:
        with self._lock:
            return self._armed

    def arm(self) -> None:
        with self._lock:
            if self._armed:
                return
            self._armed = True
        self._watcher.start()
        self.started.emit()

    def disarm(self) -> None:
        with self._lock:
            if not self._armed:
                return
            self._armed = False
        self._watcher.stop()
        self.stopped.emit()

    def poll_once(self) -> None:
        self._watcher.poll_once()

    # ------------------------------------------------------------------ core events (marshalled to GUI thread)
    def _on_core_event(self, event: dict[str, object]) -> None:
        etype = event.get("type")
        if etype == "match":
            ep = event.get("episode")
            if isinstance(ep, Episode):
                self.match.emit(ep)
        elif etype == "session_expired":
            self.session_expired.emit(event)
        elif etype == "error":
            self.error.emit(event)
