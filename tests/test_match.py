"""Pruebas de match.py: normalización, score y falso positivo."""

from __future__ import annotations

from allatu_grabber.listing import Episode
from allatu_grabber.match import is_match, matching_terms, normalize, score


def _episode(description: str) -> Episode:
    return Episode(
        guid="G1",
        date="04/12/2026",
        title="t",
        description=description,
        thumbnail="",
        canonical_url="https://example.com/player/",
    )


def test_normalize_strips_accents_and_lowercases() -> None:
    assert normalize("Lérida") == "lerida"
    assert normalize("Lleida") == "lleida"
    assert normalize("MARC") == "marc"
    assert normalize("ÁÉÍÓÚÜÑ") == "aeiouun"


def test_score_same_sentence_is_2() -> None:
    ep = _episode("Viene Marc de Lleida a competir.")
    assert score(ep) == 2
    assert is_match(ep) is True


def test_score_separate_sentences_is_1() -> None:
    ep = _episode("Viene Marc. La localidad es Lleida.")
    assert score(ep) == 1
    assert is_match(ep) is True


def test_score_only_location_is_0() -> None:
    ep = _episode("Solo la localidad Lleida aparece, otro concursante.")
    assert score(ep) == 0
    assert is_match(ep) is False


def test_score_only_name_is_0() -> None:
    ep = _episode("Viene Marc de Navarra.")
    assert score(ep) == 0
    assert is_match(ep) is False


def test_score_accented_location_matches() -> None:
    ep = _episode("Viene Marc de Lérida.")
    assert score(ep) == 2
    assert is_match(ep) is True


def test_score_marcos_is_false_positive() -> None:
    # \bmarc\b no casa con "Marcos" (no hay límite de palabra tras "marc").
    ep = _episode("Marcos llega desde Sevilla.")
    assert score(ep) == 0
    assert is_match(ep) is False
    assert matching_terms(ep) == []


def test_matching_terms() -> None:
    ep = _episode("Viene Marc de Lleida.")
    assert set(matching_terms(ep)) == {"marc", "lleida/lerida"}
    ep2 = _episode("Solo Lleida.")
    assert matching_terms(ep2) == ["lleida/lerida"]
