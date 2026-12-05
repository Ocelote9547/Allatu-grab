"""Fetch y parseado del listado del programa.

La página del programa incrusta los episodios como JSON (por ejemplo
``__NEXT_DATA__``, ``window.__INITIAL_STATE__`` o ``application/ld+json``). Las
claves exactas y la forma de los datos son específicas del sitio y se deben
verificar contra la página en directo; por eso viven isoladas aquí detrás de
los mapas de campos candidatos de :data:`mediaset.EMBEDDED_JSON_KEYS`.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin

import httpx

from .mediaset import BASE_URL, PROGRAM_URL
from .net import build_client

GUID_KEYS = ("guid", "id", "video_id", "videoId", "contentId", "content_id", "episodeId", "episode_id")
TITLE_KEYS = ("title", "name", "headline")
DESC_KEYS = ("description", "synopsis", "summary", "abstract", "body")
DATE_KEYS = (
    "date",
    "publish_date",
    "publishDate",
    "publicationDate",
    "airDate",
    "air_date",
    "releaseDate",
    "startDate",
)
THUMB_KEYS = ("thumbnail", "image", "poster", "cover", "thumb")
URL_KEYS = ("url", "canonical_url", "canonicalUrl", "link", "webpageUrl")

_NEXT_DATA_RE = re.compile(
    r'<script[^>]*id\s*=\s*["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>', re.S | re.I
)
_JSON_SCRIPT_RE = re.compile(
    r'<script[^>]*type\s*=\s*["\']application/json["\'][^>]*>(.*?)</script>', re.S | re.I
)
_WINDOW_ASSIGN_RE = re.compile(
    r"window\.[A-Za-z_$][\w$]*\s*=\s*(\{.*?\})\s*;?\s*</script>", re.S
)
_LD_JSON_RE = re.compile(
    r'<script[^>]*type\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I
)


@dataclass(frozen=True)
class Episode:
    guid: str
    date: str  # ISO (YYYY-MM-DD) o cadena vacía
    title: str
    description: str
    thumbnail_url: str | None
    canonical_url: str


def _iter_json_values(html: str) -> Iterator[Any]:
    for pattern in (_NEXT_DATA_RE, _JSON_SCRIPT_RE, _WINDOW_ASSIGN_RE, _LD_JSON_RE):
        for match in pattern.finditer(html):
            blob = match.group(1)
            try:
                yield json.loads(blob)
            except json.JSONDecodeError:
                continue


def _walk(obj: Any) -> Iterator[dict[str, Any]]:
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from _walk(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from _walk(value)


def _first(d: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        if key in d and d[key] is not None:
            return d[key]
    return None


def _to_date(value: Any) -> str:
    if not value:
        return ""
    text = str(value)
    if re.fullmatch(r"\d{8}", text):
        return f"{text[0:4]}-{text[4:6]}-{text[6:8]}"
    match = re.match(r"(\d{4}-\d{2}-\d{2})", text)
    return match.group(1) if match else text


def _map_episode(d: dict[str, Any]) -> Episode | None:
    title = _first(d, TITLE_KEYS)
    if not title:
        return None
    guid = _first(d, GUID_KEYS)
    if guid is None:
        guid = title
    url = _first(d, URL_KEYS) or ""
    if url and not url.startswith("http"):
        url = urljoin(BASE_URL, url) if url.startswith("/") else urljoin(PROGRAM_URL, url)
    return Episode(
        guid=str(guid),
        date=_to_date(_first(d, DATE_KEYS)),
        title=str(title),
        description=str(_first(d, DESC_KEYS) or ""),
        thumbnail_url=_first(d, THUMB_KEYS) or None,
        canonical_url=str(url),
    )


def fetch_episodes(
    program_url: str = PROGRAM_URL,
    client: httpx.Client | None = None,
) -> list[Episode]:
    """Descarga la página del programa y devuelve episodios normalizados."""
    client = client or build_client()
    try:
        response = client.get(program_url, timeout=30.0)
        response.raise_for_status()
        html = response.text
    except httpx.HTTPError:
        return []
    episodes: list[Episode] = []
    seen: set[str] = set()
    for value in _iter_json_values(html):
        for data in _walk(value):
            episode = _map_episode(data)
            if episode is None or episode.guid in seen:
                continue
            seen.add(episode.guid)
            episodes.append(episode)
    return episodes
