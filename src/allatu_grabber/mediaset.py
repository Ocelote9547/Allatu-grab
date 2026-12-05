"""Adaptador de endpoints de Mediaset Infinity (Espana).

ADVERTENCIA: los endpoints de este modulo siguen siendo PATRONES sin confirmar
contra la API en directo. Lo que SI esta confirmado:

- El dominio real es ``mediasetinfinity.es`` (``mitele.es`` fue renombrado y
  redirige; ``mediaset.es`` es el portal de marca, no el catalogo).
- Las paginas de episodio tienen la forma
  ``/programas-tv/<slug>/<anio>/episodios/<titulo>-<id>/player/`` donde el id
  tiene el formato ``40_020510378``.
- Los listados cuelgan de ``/programas-tv/<slug>/`` y ``/programas-tv/<slug>/<anio>/episodios/``.

Todo lo demas (claves del JSON incrustado, URL de manifiesto, endpoint de
licencia) debe verificarse en directo y vive aislado aqui.
"""

from __future__ import annotations

from typing import Final
from urllib.parse import urljoin

BASE_URL: Final = "https://www.mediasetinfinity.es"

# Pagina del programa. Confirmada.
PROGRAM_URL: Final = BASE_URL + "/programas-tv/alla-tu/"

# Hosts aceptados: el actual y los legacy que aun circulan en enlaces viejos.
ALLOWED_HOSTS: Final[tuple[str, ...]] = (
    "mediasetinfinity.es",
    "www.mediasetinfinity.es",
    "mediaset.es",
    "www.mediaset.es",
    "mitele.es",
    "www.mitele.es",
)
# Sufijos aceptados para subdominios (p. ej. www. o m.).
ALLOWED_HOST_SUFFIXES: Final[tuple[str, ...]] = (
    ".mediasetinfinity.es",
    ".mediaset.es",
    ".mitele.es",
)

# Prefijo de los identificadores de contenido (p. ej. 40_020510378). Confirmado.
CONTENT_ID_PREFIX: Final = "40_"
CONTENT_ID_RE: Final = r"40_\d{6,}"

# Claves de JSON incrustado. Sin confirmar.
EMBEDDED_JSON_KEYS: Final[tuple[str, ...]] = ("__NEXT_DATA__", "__INITIAL_STATE__", "__DATA__")

# Endpoint de licencia Widevine de reserva. Sin confirmar; se prefiere siempre
# el que venga en el ContentProtection del MPD.
LICENSE_ENDPOINT: Final = "https://www.mediasetinfinity.es/api/widevine/license"


def episode_url(program_slug: str, year: int, slug: str, content_id: str) -> str:
    """Construye la URL canonica de un episodio con el patron confirmado."""
    return urljoin(
        BASE_URL,
        f"/programas-tv/{program_slug}/{year}/episodios/{slug}-{content_id}/player/",
    )


def program_year_url(program_slug: str, year: int) -> str:
    """URL del listado de episodios de un anio concreto."""
    return urljoin(BASE_URL, f"/programas-tv/{program_slug}/{year}/episodios/")


def is_episode_url(url: str) -> bool:
    """True si la URL parece una pagina de episodio del catalogo."""
    return "/episodios/" in url and CONTENT_ID_PREFIX in url
