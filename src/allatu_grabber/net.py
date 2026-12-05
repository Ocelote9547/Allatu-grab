"""Fábrica de cliente httpx con timeouts, UA y carga de cookies desde un archivo Netscape."""

from __future__ import annotations

from pathlib import Path
from typing import Final

import httpx

USER_AGENT: Final = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

_NETSCAPE_FIELDS: Final = 7

DEFAULT_TIMEOUT = httpx.Timeout(connect=10.0, read=30.0, write=30.0, pool=10.0)


def load_netscape_cookies(path: Path) -> list[tuple[str, str, str, str]]:
    """Parsea un cookies.txt (formato Netscape) a filas (domain, path, name, value)."""
    rows: list[tuple[str, str, str, str]] = []
    try:
        raw = path.read_bytes()
    except OSError:
        return rows
    text = ""
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", errors="replace")
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < _NETSCAPE_FIELDS:
            continue
        domain, _include, path_, _secure, _expires, name, value = parts[:_NETSCAPE_FIELDS]
        rows.append((domain, path_, name, value))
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
                client.cookies.set(name, value, domain=domain or "", path=path_ or "/")
            except (KeyError, ValueError, TypeError):
                continue
    return client
