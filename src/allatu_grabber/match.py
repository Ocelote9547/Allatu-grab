"""Logica de match de concursante: pura, sin I/O.

Objetivo de match (SPEC.md): concursante "Marc" de Lleida.
Un episodio hace match cuando la descripcion contiene \bmarc\b Y
(lleida o lérida). Normalizacion: NFKD, quitar acentos, minusculas.

Score:
- 2 si nombre y localidad aparecen en la misma frase.
- 1 si aparecen en frases separadas.
- 0 si falta el nombre (la localidad sola no basta).
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

_NAME_RE = re.compile(r"\bmarc\b")
_LOC_RE = re.compile(r"\b(?:lleida|lerida)\b")
_SENTENCE_SPLIT = re.compile(r"[.!?]+…?")


def normalize(text: str) -> str:
    """NFKD, elimina acentos y pasa a minusculas."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.lower()


def _has(text: str, pattern: re.Pattern[str]) -> bool:
    return pattern.search(text) is not None


def _in_same_sentence(text: str) -> bool:
    """Devuelve True si hay una frase que contenga nombre y localidad."""
    for sentence in _SENTENCE_SPLIT.split(text):
        if not sentence.strip():
            continue
        if _NAME_RE.search(sentence) and _LOC_RE.search(sentence):
            return True
    return False


def score(episode: Any) -> int:
    """Puntaje de match sobre la descripcion del episodio.

    ``episode`` debe exponer un atributo ``description`` (str).
    Devuelve 0, 1 o 2 segun SPEC.md. Nunca lanza por I/O.
    """
    description = getattr(episode, "description", "") or ""
    text = normalize(description)

    if not _has(text, _NAME_RE):
        return 0
    if not _has(text, _LOC_RE):
        return 0
    if _in_same_sentence(text):
        return 2
    return 1


def is_match(episode: Any) -> bool:
    """True si el episodio hace match (score >= 1)."""
    return score(episode) >= 1


def matching_terms(episode: Any) -> list[str]:
    """Terminos encontrados (nombre y localidad) en la descripcion normalizada."""
    text = normalize(getattr(episode, "description", "") or "")
    found: list[str] = []
    if _has(text, _NAME_RE):
        found.append("marc")
    if _has(text, _LOC_RE):
        found.append("lleida/lerida")
    return found
