"""Adaptador de endpoints de Mediaset Infinity.

TODO/INCERTIDUMBRE: nada de lo declarado aqui ha sido confirmado contra el
servidor real excepto lo marcado. Cualquier endpoint no verificado lleva el
docstring "VERIFICAR EN VIVO" y debe tratarse como hipotetico.

Lo confirmado (Fase 0, salida real de httpx):
- La portada del listado (HTML) expone el feed theplatform en el atributo
  ``data-cs-override-id`` (base64url con prefijo "m:").
- El feed theplatform devuelve JSON paginado con campos guid, title, description,
  thumbnails y videoPageUrl.
- videoPageUrl sigue el patron del spec:
  /programas-tv/alla-tu/<año>/episodios/programa-<n>-<id>/player/
  (donde <id> puede contener guion bajo, ej. 40_020825705).
- La paginacion ?page=N del HTML NO funciona (devuelve lo mismo que la pagina 1);
  el feed usa startIndex/itemsPerPage.

Todo lo demas (licencia Widevine, MPD, manifest) esta por verificar en vivo.
"""

from __future__ import annotations

# ------------------------------------------------------------------- URLs base
LIST_PAGE_URL = (
    "https://www.mediasetinfinity.es/programas-tv/alla-tu/2026/episodios/"
)

#: URL del feed theplatform (extraida de data-cs-override-id de la portada).
#: VERIFICAR EN VIVO: path del feed y parametros byCustomValue/sort.
THEPLATFORM_FEED_URL = (
    "https://feed.entertainment.tv.theplatform.eu/f/RJmEdr/mfe-esp-prod-all-programs-v3"
)

#: Patrón de URL canonica de episodio (segun SPEC.md).
#: VERIFICAR EN VIVO: confirme que /player/ sigue siendo la pagina del reproductor.
EPISODE_PAGE_PATTERN = (
    "/programas-tv/alla-tu/{year}/episodios/programa-{num}-{guid}/player/"
)

#: CDN de imagenes (confirmado en la portada).
IMAGE_CDN_HOST = "img-prod-api2.mediasetplay.mediaset.it"

# ------------------------------------------------------------------- Endpoints no verificados
#: VERIFICAR EN VIVO: endpoint real de adquisicion de licencia Widevine.
#: pywidevine necesita un servidor de licencias; este es un placeholder.
LICENSE_ENDPOINT = "https://api.mediaset.net/license/widevine"

#: VERIFICAR EN VIVO: host de la familia de API de Mediaset (manifest/MPD).
API_HOST_FAMILY = "mediasetplay.mediaset.it / api.mediaset.net"


def feed_url(page_start: int = 1, page_size: int = 100) -> str:
    """Construye la URL del feed theplatform para una pagina.

    VERIFICAR EN VIVO: confirmar nombres de parametros (startIndex / itemsPerPage
    o start/offset) y valores validos de byCustomValue/sort.
    """
    from urllib.parse import urlencode

    params = {
        "byCustomValue": "{subBrandId}{1218756}",
        "sort": ":publishInfo_lastPublished|desc,tvSeasonEpisodeNumber|desc",
        "startIndex": page_start,
    }
    return f"{THEPLATFORM_FEED_URL}?{urlencode(params)}"


def episode_page_url(year: int, num: int, guid: str) -> str:
    """URL canonica de la pagina de reproductor de un episodio."""
    return (
        "https://www.mediasetinfinity.es"
        + EPISODE_PAGE_PATTERN.format(year=year, num=num, guid=guid)
    )
