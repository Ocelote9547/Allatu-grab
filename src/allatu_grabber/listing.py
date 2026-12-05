"""Fetch y parseado del listado del programa.

``parse_episodes`` es puro y testeable; ``fetch_episodes`` propaga los errores
de red para que el watcher pueda distinguir sesion expirada de fallo de red.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin

import httpx

from .mediaset import BASE_URL, CONTENT_ID_RE, PROGRAM_URL, is_episode_url
from .net import build_client

GUID_KEYS = ("guid", "id", "video_id", "videoId", "contentId", "content_id", "episodeId")
TITLE_KEYS = ("title", "name", "headline")
DESC_KEYS = ("description", "synopsis", "summary", "abstract")
DATE_KEYS = ("date", "publish_date", "publishDate", "publicationDate", "airDate", "releaseDate")
THUMB_KEYS = ("thumbnail", "image", "poster", "cover", "thumb")
URL_KEYS = ("url", "canonical_url", "canonicalUrl", "link", "webpageUrl")

_NEXT_DATA_RE = re.compile(
    r'<script[^>]*id\s*=\s*["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>', re.S | re.I
)
_JSON_SCRIPT_RE = re.compile(
    r'<script[^>]*type\s*=\s*["\']application/json["\'][^>]*>(.*?)</script>', re.S | re.I
)
_LD_JSON_RE = re.compile(
    r'<script[^>]*type\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I
)
_WINDOW_ASSIGN_RE = re.compile(r"window\.[A-Za-z_$][\w$]*\s*=\s*", re.S)


@dataclass(frozen=True)
class Episode:
    guid: str
    date: str
    title: str
    description: str
    thumbnail_url: str | None
    canonical_url: str


def _balanced_object(text: str, start: int) -> str | None:
    """Extrae el objeto JSON balanceado que empieza en ``start`` (ignora cadenas)."""
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return None


def _iter_json_values(html: str) -> Iterator[Any]:
    for pattern in (_NEXT_DATA_RE, _JSON_SCRIPT_RE, _LD_JSON_RE):
        for match in pattern.finditer(html):
            try:
                yield json.loads(match.group(1))
            except json.JSONDecodeError:
                continue
    for match in _WINDOW_ASSIGN_RE.finditer(html):
        blob = _balanced_object(html, match.end())
        if blob is None:
            continue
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


def _first(data: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        if data.get(key) is not None:
            return data[key]
    return None


def _to_date(value: Any) -> str:
    if not value:
        return ""
    text = str(value)
    if re.fullmatch(r"\d{8}", text):
        return f"{text[0:4]}-{text[4:6]}-{text[6:8]}"
    match = re.match(r"(\d{4}-\d{2}-\d{2})", text)
    return match.group(1) if match else text


def _map_episode(data: dict[str, Any]) -> Episode | None:
    title = _first(data, TITLE_KEYS)
    if not isinstance(title, str) or not title.strip():
        return None
    guid = _first(data, GUID_KEYS)
    url = _first(data, URL_KEYS) or ""
    url = url if isinstance(url, str) else ""
    if url and not url.startswith("http"):
        url = urljoin(BASE_URL, url) if url.startswith("/") else urljoin(PROGRAM_URL, url)
    guid_text = str(guid) if guid is not None else ""
    # Filtro: hace falta un id de contenido o una URL de episodio reconocible.
    if not (re.fullmatch(CONTENT_ID_RE, guid_text) or is_episode_url(url)):
        return None
    if not guid_text:
        match = re.search(CONTENT_ID_RE, url)
        if not match:
            return None
        guid_text = match.group(0)
    thumb = _first(data, THUMB_KEYS)
    if isinstance(thumb, dict):
        thumb = thumb.get("url") or thumb.get("src")
    return Episode(
        guid=guid_text,
        date=_to_date(_first(data, DATE_KEYS)),
        title=title.strip(),
        description=str(_first(data, DESC_KEYS) or ""),
        thumbnail_url=str(thumb) if thumb else None,
        canonical_url=url,
    )


def parse_episodes(html: str) -> list[Episode]:
    """Extrae episodios del HTML. Puro, sin E/S."""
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


def fetch_episodes(
    program_url: str = PROGRAM_URL,
    client: httpx.Client | None = None,
) -> list[Episode]:
    """Descarga la pagina del programa y devuelve los episodios.

    Propaga ``httpx.HTTPStatusError`` y ``httpx.RequestError``.
    """
    owned = client is None
    client = client or build_client()
    try:
        response = client.get(program_url, timeout=30.0)
        response.raise_for_status()
        return parse_episodes(response.text)
    finally:
        if owned:
            client.close()
