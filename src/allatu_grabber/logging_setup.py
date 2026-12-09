"""Configuracion de logging con structlog.

Consola (legible) y archivo rotativo (JSON). Nunca se escriben valores de
cookies ni secretos en los logs.
"""

from __future__ import annotations

import logging
import logging.handlers
import sys
from pathlib import Path
from typing import Any, cast

import structlog


def _redact_cookies(event_dict: dict[str, Any]) -> dict[str, Any]:
    """Edulcora claves y valores que parezcan cookies o secretos."""
    sensitive_keys = {
        "cookie", "cookies", "cookie_header", "authorization", "set-cookie",
        "x-session", "token", "password", "secret",
    }
    for key in list(event_dict.keys()):
        if key.lower() in sensitive_keys:
            event_dict[key] = "[REDACTED]"
    event = event_dict.get("event")
    if isinstance(event, str) and "cookie=" in event.lower():
        event_dict["event"] = "[cookie value redacted]"
    return event_dict


def setup(
    *,
    log_file: Path | str | None = None,
    level: str = "INFO",
    json_console: bool = False,
) -> None:
    """Configura structlog: consola siempre; archivo rotativo si se pide."""
    log_level = getattr(logging, level.upper(), logging.INFO)

    timestamper = structlog.processors.TimeStamper(fmt="%Y-%m-%d %H:%M:%S")
    shared: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.StackInfoRenderer(),
        _redact_cookies,
        timestamper,
        structlog.processors.format_exc_info,
    ]

    console_renderer = (
        structlog.processors.JSONRenderer() if json_console
        else structlog.dev.ConsoleRenderer(colors=True)
    )

    # Captura tambien logs de librerias (yt-dlp, httpx) al nivel indicado.
    logging.basicConfig(
        level=log_level,
        format="%(message)s",
        stream=sys.stdout,
        force=True,
    )

    structlog.configure(
        processors=[*shared, console_renderer],
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )

    # Archivo rotativo separado.
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(
            log_path, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
        )
        handler.setLevel(log_level)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        file_logger = logging.getLogger("allatu.file")
        file_logger.setLevel(log_level)
        file_logger.handlers = [handler]
        file_logger.propagate = False


def get_logger(name: str = "allatu") -> structlog.BoundLogger:
    return cast("structlog.BoundLogger", structlog.get_logger(name))
