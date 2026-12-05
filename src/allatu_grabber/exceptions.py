"""Fallos clasificados de una tarea de descarga."""

from __future__ import annotations

from typing import Final

GRAB_ERROR_CODES: Final[tuple[str, ...]] = (
    "geo_block",
    "session_expired",
    "invalid_key",
    "manifest_change",
    "disk",
    "network",
    "cancelled",
)


class GrabError(Exception):
    """Fallo clasificado. El codigo debe pertenecer a GRAB_ERROR_CODES."""

    def __init__(
        self,
        code: str,
        user_message: str,
        fix: str,
        cause: Exception | None = None,
    ) -> None:
        if code not in GRAB_ERROR_CODES:
            raise ValueError(f"codigo de error desconocido: {code}")
        super().__init__(user_message)
        self.code = code
        self.user_message = user_message
        self.fix = fix
        self.cause = cause

    def __str__(self) -> str:
        return f"[{self.code}] {self.user_message} (solucion: {self.fix})"
