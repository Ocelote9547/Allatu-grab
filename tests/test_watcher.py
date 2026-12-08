"""Pruebas de watcher.py: poll, match, dedupe, horario activo, backoff."""

from __future__ import annotations

from pytest_mock import MockerFixture

from allatu_grabber.config import AppSettings
from allatu_grabber.listing import Episode
from allatu_grabber.watcher import EpisodeWatcher, WatchEvent


def _make_ep(guid: str, desc: str) -> Episode:
    return Episode(
        guid=guid,
        date="04/12/2026",
        title="T",
        description=desc,
        thumbnail="",
        canonical_url="https://example.com/player/",
    )


def test_poll_once_emits_match(mocker: MockerFixture, tmp_path) -> None:
    settings = AppSettings(poll_interval=60, auto_download=False)
    watcher = EpisodeWatcher(settings=settings, state_path=tmp_path / "state.json")

    events = []
    watcher.on_event = lambda e: events.append(e)

    mocker.patch(
        "allatu_grabber.watcher.listing.fetch_episodes",
        return_value=[_make_ep("G1", "Viene Marc de Lleida a competir.")],
    )

    summary = watcher.poll_once()

    assert summary["checked"] == 1
    assert summary["matches"] == 1
    match_events = [e for e in events if e.get("event") == WatchEvent.MATCH]
    assert len(match_events) == 1
    assert match_events[0]["guid"] == "G1"


def test_poll_once_dedupe_by_seen_guid(mocker: MockerFixture, tmp_path) -> None:
    settings = AppSettings(poll_interval=60, auto_download=False)
    watcher = EpisodeWatcher(settings=settings, state_path=tmp_path / "state.json")

    events = []
    watcher.on_event = lambda e: events.append(e)

    mocker.patch(
        "allatu_grabber.watcher.listing.fetch_episodes",
        return_value=[_make_ep("G1", "Viene Marc de Lleida a competir.")],
    )

    watcher.poll_once()  # marca G1 como visto y lo notifica
    events.clear()
    watcher.poll_once()  # G1 ya visto: no debe volver a notificar

    match_events = [e for e in events if e.get("event") == WatchEvent.MATCH]
    assert match_events == []


def test_outside_active_hours_emits_error(mocker: MockerFixture, tmp_path) -> None:
    settings = AppSettings(
        poll_interval=60, active_hours_start=22, active_hours_end=8, auto_download=False
    )
    watcher = EpisodeWatcher(settings=settings, state_path=tmp_path / "state.json")
    events = []
    watcher.on_event = lambda e: events.append(e)

    watcher.poll_once()

    errs = [e for e in events if e.get("event") == WatchEvent.ERROR]
    assert any(e.get("kind") == "outside_active_hours" for e in errs)


def test_backoff_skips_poll(mocker: MockerFixture, tmp_path) -> None:
    settings = AppSettings(poll_interval=60, auto_download=False)
    watcher = EpisodeWatcher(settings=settings, state_path=tmp_path / "state.json")
    # Forzar backoff futuro.
    watcher._backoff_until = __import__("time").time() + 3600

    events = []
    watcher.on_event = lambda e: events.append(e)
    mocker.patch("allatu_grabber.watcher.listing.fetch_episodes")

    summary = watcher.poll_once()
    assert summary["checked"] == 0
    assert any(e.get("kind") == "backoff" for e in events if e.get("event") == WatchEvent.ERROR)
