"""Watcher programado: jitter, horario activo, dedupe por GUID y backoff."""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import datetime

import httpx
from apscheduler.schedulers.background import BackgroundScheduler  # type: ignore[import-untyped]
from apscheduler.triggers.interval import IntervalTrigger  # type: ignore[import-untyped]

from .config import Settings
from .exceptions import GrabError
from .listing import fetch_episodes
from .match import score
from .state import load_state, save_state

REVALIDATE_EVERY: int = 10


class Watcher:
    def __init__(
        self,
        settings: Settings,
        on_event: Callable[[dict[str, object]], None],
        client: httpx.Client,
        grab_fn: Callable[..., object] | None = None,
    ) -> None:
        from .grab import grab

        self.settings = settings
        self.on_event = on_event
        self.client = client
        self.grab_fn = grab_fn or grab
        self._scheduler: BackgroundScheduler | None = None
        self._cycle = 0
        self._failures = 0
        self._lock = threading.Lock()

    def start(self) -> None:
        self._scheduler = BackgroundScheduler()
        self._scheduler.add_job(
            self._poll,
            "interval",
            seconds=self.settings.poll_interval_seconds,
            jitter=min(60, max(1, self.settings.poll_interval_seconds // 10)),
            id="allatu_poll",
            max_instances=1,
            next_run_time=datetime.now().astimezone(),
        )
        self._scheduler.start()

    def stop(self) -> None:
        if self._scheduler is not None:
            self._scheduler.shutdown(wait=False)
            self._scheduler = None

    def poll_once(self) -> None:
        self._poll()

    def _poll(self) -> None:
        with self._lock:
            self._cycle += 1
            cycle = self._cycle
        if not self._in_active_hours():
            return
        try:
            episodes = fetch_episodes(self.settings.program_url, self.client)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code in (401, 403):
                self._emit("session_expired", status=exc.response.status_code)
            else:
                self._failure(exc)
            return
        except httpx.RequestError as exc:
            self._failure(exc)
            return

        state = load_state()
        for episode in episodes:
            if state.is_seen(episode.guid):
                continue
            points = score(episode, keyword=self.settings.keyword, locations=tuple(self.settings.locations))
            if points <= 0:
                continue
            state = state.mark(episode.guid, datetime.now().astimezone().isoformat())
            save_state(state)
            self._emit("match", episode=episode, score=points)
            if self.settings.auto_download:
                threading.Thread(
                    target=self._auto_download, args=(episode.canonical_url,), daemon=True
                ).start()

        with self._lock:
            self._failures = 0
        if cycle % REVALIDATE_EVERY == 0:
            self._emit("heartbeat", cycle=cycle)

    def _auto_download(self, url: str) -> None:
        try:
            self.grab_fn(url, on_event=self.on_event, settings=self.settings)
        except GrabError as exc:
            self._emit("error", code=exc.code, message=exc.user_message, fix=exc.fix)
        except Exception as exc:  # noqa: BLE001
            self._emit("error", code="network", message=str(exc))

    def _in_active_hours(self) -> bool:
        hour = datetime.now().astimezone().hour
        start, end = self.settings.active_hours_start, self.settings.active_hours_end
        return start <= hour < end if start <= end else hour >= start or hour < end

    def _failure(self, exc: Exception) -> None:
        self._emit("error", code="network", message=str(exc))
        with self._lock:
            self._failures += 1
            failures = self._failures
        backoff = min(self.settings.poll_interval_seconds * (2 ** min(failures - 1, 6)), 3600)
        if self._scheduler is not None:
            self._scheduler.reschedule_job(
                "allatu_poll", trigger=IntervalTrigger(seconds=backoff, jitter=min(60, backoff))
            )

    def _emit(self, event_type: str, **extra: object) -> None:
        event: dict[str, object] = {"type": event_type, "ts": datetime.now().astimezone().isoformat()}
        event.update(extra)
        self.on_event(event)
