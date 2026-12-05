"""Puntuación de coincidencia de episodios.

Coincidencia de palabras enteras, sin distinción de mayúsculas ni acentos
(NFKD + eliminación de diacríticos + minúsculas). Pura, sin E/S.
"""

from __future__ import annotations

import re
import unicodedata
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .listing import Episode

DEFAULT_KEYWORD: str = "Marc"
DEFAULT_LOCATIONS: tuple[str, ...] = ("Lleida", "Lérida")

_WORD_RE = re.compile(r"\w+", re.UNICODE)


def normalize(text: str) -> str:
    """Devuelve el texto en NFKD, sin tildes y en minúsculas."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", str(text))
    return "".join(ch for ch in text if not unicodedata.combining(ch)).lower()


def _words(text: str) -> set[str]:
    return set(_WORD_RE.findall(normalize(text)))


def score(
    episode: "Episode",
    keyword: str = DEFAULT_KEYWORD,
    locations: tuple[str, ...] = DEFAULT_LOCATIONS,
) -> int:
    """Puntaje de coincidencia de un episodio.

    2 puntos si la palabra clave está en el título, 1 si está en la
    descripción. La ubicación debe estar presente al menos en uno de los dos
    campos para que el episodio cuente como coincidencia.
    """
    title_words = _words(episode.title)
    desc_words = _words(episode.description)
    location_forms = {normalize(loc) for loc in locations if loc}
    if not location_forms:
        return 0
    if location_forms.isdisjoint(title_words) and location_forms.isdisjoint(desc_words):
        return 0
    points = 0
    kw = normalize(keyword)
    if kw and kw in title_words:
        points += 2
    if kw and kw in desc_words:
        points += 1
    return points


def is_match(
    episode: "Episode",
    keyword: str = DEFAULT_KEYWORD,
    locations: tuple[str, ...] = DEFAULT_LOCATIONS,
) -> bool:
    return score(episode, keyword=keyword, locations=locations) > 0
