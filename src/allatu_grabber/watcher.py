"""Watcher programado con APScheduler.

Ejecuta ciclos de sondeo con jitter, guarda dentro del horario activo, deduplica
por GUID visto, revalida la sesión cada N ciclos, aplica backoff ante fallos y
emite eventos tipados (match, session_expired, error).
"""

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
from .state import PollState, load_state, save_state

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

    # ------------------------------------------------------------------ lifecycle
    def start(self) -> BackgroundScheduler:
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
        return self._scheduler

    def stop(self) -> None:
        if self._scheduler is not None:
            self._scheduler.shutdown(wait=False)
            self._scheduler = None

    def poll_once(self) -> None:
        self._poll()

    # ------------------------------------------------------------------ poll cycle
    def _poll(self) -> None:
        with self._lock:
            self._cycle += 1
            cycle = self._cycle

        if not self._in_active_hours():
            return

        try:
            state: PollState = load_state()
            episodes = fetch_episodes(self.settings.program_url, self.client)
            locations = tuple(self.settings.locations)
            keyword = self.settings.keyword
            for ep in episodes:
                if state.is_seen(ep.guid):
                    continue
                if score(ep, keyword=keyword, locations=locations) <= 0:
                    continue
                # Coincidencia: se persiste el GUID ANTES de notificar.
                now = datetime.now().astimezone().isoformat()
                state = state.mark(ep.guid, now)
                save_state(state)
                self._emit(
                    "match",
                    episode=ep,
                    score=score(ep, keyword=keyword, locations=locations),
                )
                if self.settings.auto_download:
                    try:
                        self.grab_fn(ep.canonical_url, on_event=self.on_event)
                    except GrabError as exc:
                        self._emit("error", code=exc.code, message=exc.user_message, fix=exc.fix)
                    except Exception as exc:  # no falla el ciclo por una descarga
                        self._emit("error", code="network", message=str(exc))
            if cycle % REVALIDATE_EVERY == 0:
                self._revalidate_session()
            with self._lock:
                self._failures = 0
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code in (401, 403):
                self._emit("session_expired", status=exc.response.status_code)
            else:
                self._record_failure(exc)
        except Exception as exc:  # noqa: BLE001
            self._record_failure(exc)

    def _revalidate_session(self) -> None:
        try:
            fetch_episodes(self.settings.program_url, self.client)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code in (401, 403):
                self._emit("session_expired", status=exc.response.status_code)
        except Exception:
            pass  # fallo de red; se gestiona con el backoff del próximo ciclo

    # ------------------------------------------------------------------ helpers
    def _in_active_hours(self) -> bool:
        now = datetime.now().astimezone()
        start = self.settings.active_hours_start
        end = self.settings.active_hours_end
        if start <= end:
            return start <= now.hour < end
        return now.hour >= start or now.hour < end

    def _record_failure(self, exc: Exception) -> None:
        self._emit("error", code="network", message=str(exc))
        with self._lock:
            self._failures += 1
            failures = self._failures
        backoff = min(self.settings.poll_interval_seconds * (2 ** min(failures - 1, 6)), 3600)
        if self._scheduler is not None:
            self._scheduler.reschedule_job(
                "allatu_poll",
                trigger=IntervalTrigger(seconds=backoff, jitter=min(60, backoff)),
            )

    def _emit(self, etype: str, **extra: object) -> None:
        event: dict[str, object] = {"type": etype, "ts": datetime.now().astimezone().isoformat()}
        event = {**event, **extra}
        if self.on_event is not None:
            self.on_event(event)
