"""Pruebas de puntuacion de coincidencia (match.py).

Coincidencia de palabra entera, sin distincion de mayusculas ni acentos.
"""

from __future__ import annotations

from allatu_grabber.listing import Episode
from allatu_grabber.match import is_match, normalize, score


def _ep(title: str, description: str, guid: str = "g1") -> Episode:
    return Episode(
        guid=guid,
        date="2024-01-01",
        title=title,
        description=description,
        thumbnail_url=None,
        canonical_url="http://example.com/e",
    )


def test_normalize_removes_accents_and_lowercases() -> None:
    assert normalize("Lérida") == "lerida"
    assert normalize("LLEIDA") == "lleida"
    assert normalize("Marc") == "marc"
    assert normalize("") == ""


def test_score_title_hit_with_location_is_two() -> None:
    assert score(_ep("Capitulo de Marc en Lleida", "descripcion cualquiera")) == 2


def test_score_description_hit_with_location_is_one() -> None:
    assert score(_ep("Programa de Lleida", "aqui estuvo Marc")) == 1


def test_score_both_fields_is_three() -> None:
    assert score(_ep("Marc en Lleida", "Marc y Lleida")) == 3


def test_score_keyword_without_location_is_zero() -> None:
    assert score(_ep("Marc de Madrid", "descripcion")) == 0


def test_score_location_without_keyword_is_zero() -> None:
    assert score(_ep("Invitado de Lleida", "descripcion")) == 0


def test_score_lerida_accent_matches_lleida() -> None:
    assert score(_ep("Marc de Lérida", "descripcion")) == 2


def test_score_is_case_insensitive() -> None:
    assert score(_ep("MARC DE LLEIDA", "descripcion")) == 2


def test_score_whole_word_marcos_is_false_positive() -> None:
    # "marc" no es palabra entera dentro de "marcos".
    assert score(_ep("Marcos de Lleida", "descripcion")) == 0
    assert not is_match(_ep("Marcos de Lleida", "descripcion"))


def test_is_match_true_and_false() -> None:
    assert is_match(_ep("Marc en Lleida", "x"))
    assert not is_match(_ep("Juan de Madrid", "x"))
