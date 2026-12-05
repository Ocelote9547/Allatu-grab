"""Clasificación de fallos de las tareas de descarga (grab).

Cada fallo lleva un código estable, un mensaje de usuario en español y una
solución sugerida. Los códigos son los únicos permitidos:
geo_block, session_expired, invalid_key, manifest_change, disk, network,
cancelled.
"""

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
    """Fallo clasificado de una tarea de descarga."""

    def __init__(
        self,
        code: str,
        user_message: str,
        fix: str,
        cause: Exception | None = None,
    ) -> None:
        super().__init__(user_message)
        self.code = code
        self.user_message = user_message
        self.fix = fix
        self.cause = cause

    def __str__(self) -> str:
        return f"[{self.code}] {self.user_message} (solución: {self.fix})"
