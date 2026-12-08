"""Vigilante del listado de episodios.

Job de APScheduler con jitter, guardia de horario activo, deduplicacion por
GUID visto, revalidacion de sesion cada 10 ciclos, backoff ante fallos y
eventos tipados: match, session_expired, error.

Todo sincrono; apto para envolverse en un hilo por la futura capa Qt.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from apscheduler.schedulers.background import BackgroundScheduler  # type: ignore[import-untyped]
from apscheduler.triggers.interval import IntervalTrigger  # type: ignore[import-untyped]

from . import listing, match
from .config import AppSettings
from .grab import grab
from .notify import Notifier
from .state import State


class WatchEvent:
    MATCH = "match"
    SESSION_EXPIRED = "session_expired"
    ERROR = "error"


class EpisodeWatcher:
    def __init__(
        self,
        *,
        settings: Optional[AppSettings] = None,
        state_path: str | Path | None = None,
        on_event: Optional[Callable[[dict[str, Any]], None]] = None,
        notifier: Optional[Notifier] = None,
    ) -> None:
        self.settings = settings or AppSettings()
        self.state = State(state_path or self.settings.state_path()).load()
        self.on_event = on_event
        self.notifier = notifier or Notifier()
        self.scheduler = BackgroundScheduler()
        self._lock = threading.Lock()
        self._cycle = 0
        self._consecutive_failures = 0
        self._backoff_until = 0.0

    # ------------------------------------------------------------ helpers
    def _emit(self, event_type: str, **extra: Any) -> None:
        event = {"event": event_type, "ts": time.time(), **extra}
        if self.on_event:
            try:
                self.on_event(event)
            except Exception:
                pass

    def _in_active_hours(self) -> bool:
        now = datetime.now().hour
        start = self.settings.active_hours_start
        end = self.settings.active_hours_end
        if start <= end:
            return start <= now < end
        # Rango que cruza medianoche (ej. 22 -> 8)
        return now >= start or now < end

    def _should_backoff(self) -> bool:
        return time.time() < self._backoff_until

    def _record_failure(self) -> None:
        self._consecutive_failures += 1
        delay = min(60 * (2 ** min(self._consecutive_failures, 6)), 3600)
        self._backoff_until = time.time() + delay

    def _record_success(self) -> None:
        self._consecutive_failures = 0
        self._backoff_until = 0.0

    # ------------------------------------------------------------ session
    def _revalidate_session(self) -> None:
        """Revalidacion de sesion cada 10 ciclos (placeholder VERIFICAR EN VIVO)."""
        self._cycle += 1
        if self._cycle % 10 != 0:
            return
        # VERIFICAR EN VIVO: comprobar que las cookies siguen validas (p.e.
        # request a la portada y detectar muro de login/401).
        cookies_ok = bool(self.settings.cookies_path and self.settings.cookies_path.exists())
        if not cookies_ok:
            self._emit(WatchEvent.SESSION_EXPIRED, message="Sesion posiblemente expirada (sin cookies).")

    # ------------------------------------------------------------ poll
    def poll_once(self) -> dict[str, Any]:
        """Ejecuta un poll: lista, filtra por seen, busca matches."""
        summary = {"checked": 0, "matches": 0, "downloaded": 0, "skipped_seen": 0}
        try:
            if self._should_backoff():
                self._emit("error", kind="backoff", message="Esperando por backoff tras fallos previos")
                return summary
            if not self._in_active_hours():
                self._emit("error", kind="outside_active_hours", message="Fuera del horario activo")
                return summary

            self._revalidate_session()
            episodes = listing.fetch_episodes(seen_guids=self.state.seen)
            summary["checked"] = len(episodes)

            for ep in episodes:
                summary["skipped_seen"] += 1 if ep.guid in self.state.seen else 0
                s = match.score(ep)
                if s <= 0:
                    continue
                # Match: write-before-notify -> marcar seen Y persistir ANTES de notificar.
                if not self.state.mark_seen(ep.guid):
                    continue  # ya procesado (doble comprobacion por race)
                summary["matches"] += 1
                self._emit(
                    WatchEvent.MATCH,
                    guid=ep.guid,
                    title=ep.title,
                    date=ep.date,
                    score=s,
                    thumbnail=ep.thumbnail,
                    url=ep.canonical_url,
                )
                self.notifier.notify_match(
                    title=ep.title,
                    episode_date=ep.date,
                    guid=ep.guid,
                    thumbnail=ep.thumbnail,
                    episode_url=ep.canonical_url,
                )
                if self.settings.auto_download:
                    res = grab(
                        ep.canonical_url,
                        self.settings.output_dir,
                        settings=self.settings,
                        cookies_path=self.settings.cookies_path,
                        wvd_path=self.settings.wvd_path,
                    )
                    if res.ok:
                        summary["downloaded"] += 1

            self.state.set_newest(episodes[0].guid if episodes else self.state.newest_guid or "")
            self._record_success()
        except Exception as exc:  # nunca deja el watcher caído
            self._record_failure()
            self._emit(WatchEvent.ERROR, kind=type(exc).__name__, message=str(exc))
        return summary

    # ------------------------------------------------------------ run
    def watch(self, once: bool = False) -> None:
        if once:
            self.poll_once()
            return

        trigger = IntervalTrigger(seconds=self.settings.poll_interval, jitter=0.25)
        self.scheduler.add_job(self.poll_once, trigger=trigger, id="allatu_poll", replace_existing=True)
        self.scheduler.start()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            self.scheduler.shutdown(wait=False)

    def stop(self) -> None:
        self.scheduler.shutdown(wait=False)
