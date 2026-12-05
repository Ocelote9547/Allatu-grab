"""QThread worker that runs the episode watcher loop off the GUI thread."""

from __future__ import annotations

import threading
import time

from PySide6.QtCore import QThread, Signal

from allatu_grabber.config import AppSettings
from allatu_grabber.watcher import EpisodeWatcher


class WatchWorker(QThread):
    """Periodically polls the list and emits match/error events."""

    match_found = Signal(dict)
    session_expired = Signal(str)
    error = Signal(dict)
    polled = Signal(dict)

    def __init__(
        self,
        settings: AppSettings | None = None,
        state_path=None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.settings = settings or AppSettings()
        self.state_path = state_path
        self._running = False
        self._armed = False
        self._watcher: EpisodeWatcher | None = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ API
    def arm(self, armed: bool) -> None:
        with self._lock:
            self._armed = bool(armed)

    def stop(self) -> None:
        with self._lock:
            self._running = False

    # ------------------------------------------------------------------ QThread
    def run(self) -> None:
        self._running = True
        watcher = EpisodeWatcher(
            settings=self.settings,
            state_path=self.state_path,
            on_event=self._collect_event,
        )
        self._watcher = watcher
        while True:
            with self._lock:
                running = self._running
                armed = self._armed
            if not running:
                break
            if armed:
                events: list[dict] = []

                def on_event(event: dict, _buf: list = events) -> None:
                    _buf.append(event)

                watcher.on_event = on_event
                summary = watcher.poll_once()
                self.polled.emit(summary)
                for event in events:
                    kind = event.get("event", "")
                    if kind == "match":
                        self.match_found.emit(event)
                    elif kind == "session_expired":
                        self.session_expired.emit(event.get("message", ""))
                    elif kind == "error":
                        self.error.emit(event)
            # Sleep in small increments so stop() is responsive.
            interval = max(self.settings.poll_interval, 30)
            for _ in range(int(interval * 10)):
                with self._lock:
                    if not self._running:
                        break
                time.sleep(0.1)
        self._watcher = None

    def _collect_event(self, event: dict) -> None:
        # Stored into the per-poll list via on_event closure in run().
        pass
