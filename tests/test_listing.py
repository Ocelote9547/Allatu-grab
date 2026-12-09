"""Pruebas de listing.py: parseo contra fixture y parada por GUID visto."""

from __future__ import annotations

from types import SimpleNamespace

import httpx
from pytest_mock import MockerFixture

from allatu_grabber.listing import Episode, fetch_episodes


class _FakeResponse:
    def __init__(self, json_data: dict) -> None:
        self._json = json_data

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._json


class _FakeClient:
    def __init__(self, json_data: dict) -> None:
        self._json = json_data
        self.closed = False

    def get(self, url: str, *, timeout: float) -> _FakeResponse:
        assert "startIndex=1" in url or "startIndex%3D1" in url
        return _FakeResponse(self._json)

    def close(self) -> None:
        self.closed = True


def test_fetch_episodes_parses_fixture(
    mocker: MockerFixture, feed_page_1: dict
) -> None:
    client = _FakeClient(feed_page_1)
    mocker.patch("allatu_grabber.listing.new_client", return_value=client)

    episodes = fetch_episodes(max_pages=1)

    assert len(episodes) == 3
    ep0 = episodes[0]
    assert isinstance(ep0, Episode)
    assert ep0.guid == "M500032900028200"
    assert ep0.date == "04/12/2026"
    assert "Marc" in ep0.title or "Alla tu" in ep0.title
    assert "Lleida" in ep0.description
    assert ep0.thumbnail.startswith("https://static2.mediasetplay.mediaset.it/")
    assert ep0.canonical_url.endswith("/programa-282-40_020825705/player/")
    assert client.closed


def test_fetch_episodes_stops_at_seen_guid(
    mocker: MockerFixture, feed_page_1: dict
) -> None:
    client = _FakeClient(feed_page_1)
    mocker.patch("allatu_grabber.listing.new_client", return_value=client)

    seen = {"M500032900028200", "M500032900028100"}
    episodes = fetch_episodes(seen_guids=seen, max_pages=1)

    # El primer GUID está visto -> se detiene inmediatamente, 0 episodios.
    assert episodes == []


def test_fetch_episodes_handles_network_error(mocker: MockerFixture) -> None:
    def boom(*args, **kwargs):
        raise httpx.RequestError("red caída", request=SimpleNamespace())

    client = SimpleNamespace(get=boom, close=lambda: None)
    mocker.patch("allatu_grabber.listing.new_client", return_value=client)

    episodes = fetch_episodes(max_pages=1)
    assert episodes == []
