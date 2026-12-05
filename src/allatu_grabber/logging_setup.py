"""Logging con structlog: consola y archivo rotativo.

 Nunca se escriben valores de cookies ni secretos en el log.
"""

from __future__ import annotations

import logging
import logging.handlers
import sys
from collections.abc import Callable, Iterable, Mapping, MutableMapping
from pathlib import Path
from typing import Any, cast

import structlog
from structlog.stdlib import ProcessorFormatter

from .config import config_dir

LOG_FILE = config_dir() / "allatu-grabber.log"

_SECRET_KEYS: tuple[str, ...] = (
    "cookie",
    "cookies",
    "set-cookie",
    "authorization",
    "wvd",
    "license",
    "password",
    "secret",
    "token",
)


def _scrub_secrets(
    logger: object, method_name: str, event_dict: dict[str, object]
) -> dict[str, object]:
    for key in list(event_dict.keys()):
        low = str(key).lower()
        if low in _SECRET_KEYS or "cookie" in low or "authorization" == low:
            event_dict[key] = "***"
    return event_dict


def setup(level: str = "INFO", log_file: Path | None = None) -> None:
    log_file = log_file or LOG_FILE
    log_file.parent.mkdir(parents=True, exist_ok=True)

    processors: list[object] = [
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        _scrub_secrets,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
    ]
    structlog.configure(
        processors=cast(
            "Iterable[Callable[[Any, str, MutableMapping[str, Any]], Mapping[str, Any] | str | bytes | bytearray | tuple[Any, ...]]]",
            processors,
        ),
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(ProcessorFormatter(processor=structlog.dev.ConsoleRenderer(colors=False)))

    file_handler = logging.handlers.RotatingFileHandler(
        log_file, maxBytes=5_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(ProcessorFormatter(processor=structlog.processors.JSONRenderer()))

    logging.basicConfig(
        handlers=[console_handler, file_handler],
        level=getattr(logging, level.upper(), logging.INFO),
        force=True,
    )
