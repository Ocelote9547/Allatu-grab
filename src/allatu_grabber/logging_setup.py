"""Logging con structlog a consola y archivo rotativo. Nunca loguea cookies."""

from __future__ import annotations

import logging
import logging.handlers
import sys
from pathlib import Path
from typing import Any

import structlog
from structlog.stdlib import ProcessorFormatter

from .config import config_dir

_SECRET_KEYS = frozenset(
    {"cookie", "cookies", "set-cookie", "authorization", "password", "secret", "token",
     "x-dt-auth-token", "challenge", "license_response"}
)


def log_file() -> Path:
    return config_dir() / "allatu-grabber.log"


def _scrub_secrets(logger: Any, method: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    for key in list(event_dict):
        low = str(key).lower()
        if low in _SECRET_KEYS or low.endswith("_token"):
            event_dict[key] = "***"
    return event_dict


def setup(level: str = "INFO", target: Path | None = None) -> None:
    target = target or log_file()
    target.parent.mkdir(parents=True, exist_ok=True)

    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            _scrub_secrets,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(
        ProcessorFormatter(
            processor=structlog.dev.ConsoleRenderer(colors=False),
            foreign_pre_chain=[_scrub_secrets],
        )
    )
    rotating = logging.handlers.RotatingFileHandler(
        target, maxBytes=5_000_000, backupCount=3, encoding="utf-8"
    )
    rotating.setFormatter(
        ProcessorFormatter(
            processor=structlog.processors.JSONRenderer(),
            foreign_pre_chain=[_scrub_secrets],
        )
    )
    logging.basicConfig(
        handlers=[console, rotating],
        level=getattr(logging, level.upper(), logging.INFO),
        force=True,
    )
