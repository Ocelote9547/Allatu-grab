"""Cliente HTTP compartido.

Unica fabrica de ``httpx.Client`` con timeouts sensatos, UA de navegador y
carga de jar de cookies en formato Netscape (cookies.txt).
"""

from __future__ import annotations

from pathlib import Path

import httpx

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0 Safari/537.36"
)

DEFAULT_TIMEOUT = httpx.Timeout(
    connect=15.0,
    read=30.0,
    write=30.0,
    pool=15.0,
)


def load_netscape_cookies(jar: httpx.Cookies, cookies_path: Path | str) -> int:
    """Carga cookies desde un archivo Netscape (cookies.txt) en el jar.

    Ignora lineas de comentario (``#``) y malformadas. Devuelve el numero de
    cookies cargadas. Nunca lanza excepcion por archivo faltante (devuelve 0).
    """
    path = Path(cookies_path)
    if not path.exists():
        return 0
    loaded = 0
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return 0
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 7:
            continue
        domain, include_subdomains, path_, secure, expires, name, value = parts[:7]
        try:
            jar.set(
                name,
                value,
                domain=domain,
                path=path_ or "/",
                secure=secure.lower() == "true",
            )
            loaded += 1
        except Exception:  # pragma: no cover - defensive, nunca rompe el cliente
            continue
    return loaded


def new_client(
    *,
    cookies_path: Path | str | None = None,
    user_agent: str = DEFAULT_USER_AGENT,
    timeout: httpx.Timeout | None = None,
    follow_redirects: bool = True,
    verify: bool = True,
) -> httpx.Client:
    """Crea un ``httpx.Client`` listo para usar.

    - Cabecera ``User-Agent`` de navegador.
    - Cookie jar cargado desde ``cookies_path`` si se indica.
    - Timeouts razonables y redirect automatico.
    """
    client = httpx.Client(
        headers={"User-Agent": user_agent},
        timeout=timeout or DEFAULT_TIMEOUT,
        follow_redirects=follow_redirects,
        verify=verify,
    )
    if cookies_path:
        load_netscape_cookies(client.cookies, cookies_path)
    return client
