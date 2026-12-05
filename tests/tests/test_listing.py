"""Parseo del listado contra un fixture guardado."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from allatu_grabber.listing import fetch_episodes, parse_episodes

FIXTURE = Path(__file__).parent / "fixtures" / "listing.html"


@pytest.fixture(scope="module")
def html() -> str:
    return FIXTURE.read_text(encoding="utf-8")


def test_extrae_solo_episodios_reales(html: str) -> None:
    episodes = parse_episodes(html)
    assert [ep.guid for ep in episodes] == ["40_020510378", "40_019340221"]


def test_descarta_dicts_sin_id_de_contenido(html: str) -> None:
    episodes = parse_episodes(html)
    titles = {ep.title for ep in episodes}
    assert "¡Allá tú!" not in titles
    assert "Menú" not in titles


def test_deduplica_por_guid(html: str) -> None:
    episodes = parse_episodes(html)
    assert len(episodes) == len({ep.guid for ep in episodes})


def test_normaliza_fecha_de_ocho_digitos(html: str) -> None:
    assert parse_episodes(html)[0].date == "2026-12-01"


def test_propaga_error_http() -> None:
    from tests.conftest import FakeClient

    with pytest.raises(Exception):
        fetch_episodes("https://www.mediasetinfinity.es/programas-tv/alla-tu/", FakeClient("", 403))


def test_html_sin_json_devuelve_vacio() -> None:
    assert parse_episodes("<html><body>nada</body></html>") == []


def test_json_truncado_no_rompe() -> None:
    assert parse_episodes('<script>window.x = {"a": {"b": 1};</script>') == []
