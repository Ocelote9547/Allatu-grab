"""Coincidencia por palabra entera, sin mayusculas ni acentos."""

from __future__ import annotations

from allatu_grabber.listing import Episode
from allatu_grabber.match import is_match, normalize, score


def ep(title: str, description: str = "", guid: str = "40_000000001") -> Episode:
    return Episode(guid, "2026-01-01", title, description, None, "https://x/e")


def test_normalize_quita_acentos_y_minusculas() -> None:
    assert normalize("Lérida") == "lerida"
    assert normalize("MARC") == "marc"
    assert normalize("") == ""


def test_titulo_con_lugar_puntua_dos() -> None:
    assert score(ep("Marc en Lleida")) == 2


def test_descripcion_con_lugar_puntua_uno() -> None:
    assert score(ep("Programa de Lleida", "estuvo Marc")) == 1


def test_ambos_campos_puntuan_tres() -> None:
    assert score(ep("Marc en Lleida", "Marc y Lleida")) == 3


def test_palabra_sin_lugar_no_cuenta() -> None:
    assert score(ep("Marc de Madrid")) == 0


def test_lugar_sin_palabra_no_cuenta() -> None:
    assert score(ep("Invitado de Lleida")) == 0


def test_lerida_con_acento_equivale() -> None:
    assert score(ep("Marc de Lérida")) == 2


def test_marcos_no_es_marc() -> None:
    assert score(ep("Marcos de Lleida")) == 0
    assert not is_match(ep("Marcos de Lleida"))


def test_is_match_verdadero_y_falso() -> None:
    assert is_match(ep("Marc en Lleida"))
    assert not is_match(ep("Juan de Madrid"))
