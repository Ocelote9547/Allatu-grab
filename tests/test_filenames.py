"""Sanitizado de nombres para NTFS."""

from __future__ import annotations

import pytest

from allatu_grabber.grab import sanitize_filename, slugify


@pytest.mark.parametrize("raw", ["a:b", "a/b", "a\\b", "a?b", "a*b", 'a"b', "a<b>c|d"])
def test_quita_caracteres_invalidos(raw: str) -> None:
    assert sanitize_filename(raw) == "ab"


def test_prefija_nombres_reservados() -> None:
    assert sanitize_filename("CON") == "_CON"
    assert sanitize_filename("lpt1.mp4") == "_lpt1.mp4"


def test_recorta_puntos_y_espacios_finales() -> None:
    assert sanitize_filename("  hola.  ") == "hola"


def test_limita_longitud() -> None:
    assert len(sanitize_filename("x" * 400)) == 120


def test_vacio() -> None:
    assert sanitize_filename("...") == ""


def test_slugify_normaliza() -> None:
    assert slugify("¡Allá tú! 01/12") == "alla_tu_0112"
