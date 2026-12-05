"""Fabrica de cliente httpx con timeouts, UA y carga de cookies Netscape."""

from __future__ import annotations

from pathlib import Path
from typing import Final

import httpx

USER_AGENT: Final = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

_NETSCAPE_FIELDS: Final = 7
_HTTPONLY_PREFIX: Final = "#HttpOnly_"

DEFAULT_TIMEOUT = httpx.Timeout(connect=10.0, read=30.0, write=30.0, pool=10.0)


def _decode(raw: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def load_netscape_cookies(path: Path) -> list[tuple[str, str, str, str]]:
    """Parsea cookies.txt a filas (domain, path, name, value).

    Las cookies HttpOnly llegan con el prefijo ``#HttpOnly_`` delante del
    dominio. Se procesan como lineas normales: son justo las de sesion.
    """
    rows: list[tuple[str, str, str, str]] = []
    try:
        raw = path.read_bytes()
    except OSError:
        return rows
    for line in _decode(raw).splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith(_HTTPONLY_PREFIX):
            line = line[len(_HTTPONLY_PREFIX) :]
        elif line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < _NETSCAPE_FIELDS:
            continue
        domain, _include, path_, _secure, _expires, name, value = parts[:_NETSCAPE_FIELDS]
        if not name:
            continue
        rows.append((domain.lstrip("."), path_ or "/", name, value))
    return rows


def build_client(
    cookies_path: Path | None = None,
    timeout: httpx.Timeout | None = None,
) -> httpx.Client:
    client = httpx.Client(
        timeout=timeout or DEFAULT_TIMEOUT,
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
    )
    if cookies_path is not None and cookies_path.is_file():
        for domain, path_, name, value in load_netscape_cookies(cookies_path):
            try:
                if domain:
                    client.cookies.set(name, value, domain=domain, path=path_)
                else:
                    client.cookies.set(name, value)
            except (KeyError, ValueError, TypeError):
                continue
    return client
