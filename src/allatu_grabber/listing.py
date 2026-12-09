"""Listado de episodios de "¡Allá tú!".

Obtiene y parsea el listado paginado (feed JSON theplatform, cuya URL se
encuentra en ``data-cs-override-id`` de la portada) y devuelve episodios
normalizados. La paginacion se detiene al llegar a un GUID ya visto.

Campos normalizados: guid, date, title, description, thumbnail URL, canonical URL.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import httpx

from . import mediaset
from .net import new_client


class Episode:
    """Episodio normalizado del listado."""

    def __init__(
        self,
        *,
        guid: str,
        date: str,
        title: str,
        description: str,
        thumbnail: str,
        canonical_url: str,
    ) -> None:
        self.guid = guid
        self.date = date
        self.title = title
        self.description = description
        self.thumbnail = thumbnail
        self.canonical_url = canonical_url

    def __repr__(self) -> str:  # pragma: no cover - debug
        return f"Episode(guid={self.guid!r}, date={self.date!r}, title={self.title!r})"


def _parse_entry(entry: dict[str, Any]) -> Episode:
    guid = str(entry.get("guid") or "")
    title = str(entry.get("title") or "")
    description = str(entry.get("description") or entry.get("longDescription") or "")
    enriched = str(entry.get("mediasetprogram$enrichedTitle") or "")
    display_title = enriched or title or "Sin titulo"
    thumbnails = entry.get("thumbnails") or {}
    poster = thumbnails.get("image_keyframe_poster") or {}
    thumbnail = str(poster.get("url") or "")
    canonical_url = str(
        entry.get("mediasetprogram$videoPageUrl") or entry.get("link") or ""
    )
    return Episode(
        guid=guid,
        date=title,
        title=display_title,
        description=description,
        thumbnail=thumbnail,
        canonical_url=canonical_url,
    )


def fetch_episodes(
    *,
    seen_guids: Iterable[str] | None = None,
    client: httpx.Client | None = None,
    max_pages: int = 50,
) -> list[Episode]:
    """Descarga paginas del feed y devuelve episodios normalizados.

    Se detiene (y devuelve lo acumulado) al encontrar un GUID ya presente en
    ``seen_guids``, ya que el feed esta ordenado del mas nuevo al mas viejo.
    """
    seen = set(seen_guids or [])
    close_client = False
    if client is None:
        client = new_client()
        close_client = True

    episodes: list[Episode] = []
    start_index = 1
    try:
        for _ in range(max_pages):
            url = mediaset.feed_url(page_start=start_index)
            try:
                resp = client.get(url, timeout=30.0)
                resp.raise_for_status()
                data = resp.json()
            except Exception:
                # Error de red/parseo en esta pagina: detenemos la paginacion.
                break

            entries = data.get("entries") or []
            if not entries:
                break

            stop = False
            for entry in entries:
                ep = _parse_entry(entry)
                if not ep.guid:
                    continue
                if ep.guid in seen:
                    stop = True
                    break
                episodes.append(ep)

            if stop:
                break

            # El servidor devuelve como maximo 100 entradas por pagina; si trae
            # menos de 100, es la ultima.
            if len(entries) < 100:
                break
            start_index += 100
    finally:
        if close_client:
            client.close()

    return episodes
