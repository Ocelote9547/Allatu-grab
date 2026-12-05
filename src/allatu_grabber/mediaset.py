"""Adaptador de endpoints de Mediaset Infinity / Telecinco.

ADVERTENCIA: las URL y selectores de este módulo son PATRONES que deben
verificarse contra el sitio en directo. Ningún endpoint de aquí se ha
confirmado contra la API real de Mediaset; se mantienen isolados para que el
resto del código no dependa de endpoints inventados.
"""

from __future__ import annotations

from typing import Final
from urllib.parse import urljoin

BASE_URL: Final = "https://www.mediaset.es"
# Página del programa ¡Allá tu! (Telecinco). URL por verificar en directo.
PROGRAM_URL: Final = BASE_URL + "/infinity/on-demand/tv-shows/alla-tu/"
ALLOWED_HOSTS: Final[tuple[str, ...]] = (
    "mediaset.es",
    "www.mediaset.es",
    "mitele.es",
    "www.mitele.es",
)
# Claves de JSON embebido en la página del programa. Por verificar en directo.
EMBEDDED_JSON_KEYS: Final[tuple[str, ...]] = ("__NEXT_DATA__", "__INITIAL_STATE__", "__DATA__")
# Endpoint de licencia Widevine de reserva (no confirmado).
LICENSE_ENDPOINT: Final = "https://license.mediaset.es/widevine/license"


def episode_url(program_slug: str, guid: str) -> str:
    return urljoin(BASE_URL, f"/infinity/on-demand/tv-shows/{program_slug}/episodes/{guid}/")


def manifest_url_for(content_id: str) -> str:
    return urljoin(BASE_URL, f"/infinity/api/content/{content_id}/manifest.mpd")  # no confirmado
