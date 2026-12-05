"""Severity status chip (inline feedback)."""

from __future__ import annotations

from PySide6 import QtCore, QtWidgets

from ..theme import DANGER, MUTED, SUCCESS, WARNING

_CHIP_COLOR = {
    "ok": SUCCESS,
    "warn": WARNING,
    "error": DANGER,
    "muted": MUTED,
}

_CHIP_BG = {
    "ok": "rgba(34, 197, 94, 0.12)",
    "warn": "rgba(245, 158, 11, 0.12)",
    "error": "rgba(239, 68, 68, 0.12)",
}

_CHIP_BORDER = {
    "ok": "rgba(34, 197, 94, 0.35)",
    "warn": "rgba(245, 158, 11, 0.35)",
    "error": "rgba(239, 68, 68, 0.35)",
}


class StatusChip(QtWidgets.QLabel):
    """Small pill-shaped chip showing a status severity."""

    def __init__(self, severity: str = "muted", text: str = "", parent=None) -> None:
        super().__init__(text, parent)
        self.setAlignment(QtCore.Qt.AlignCenter)
        self.setCursor(QtCore.Qt.PointingHandCursor if False else QtCore.Qt.ArrowCursor)
        self.set_severity(severity)

    def set_severity(self, severity: str) -> None:
        color = _CHIP_COLOR.get(severity, MUTED)
        bg = _CHIP_BG.get(severity, "transparent")
        border = _CHIP_BORDER.get(severity, "#2A3038")
        self.setStyleSheet(
            f"QLabel {{"
            f"background: {bg};"
            f"border: 1px solid {border};"
            f"border-radius: 10px;"
            f"color: {color};"
            f"font-size: 12px;"
            f"font-weight: 600;"
            f"padding: 4px 10px;"
            f"min-height: 24px;"
            f"}}"
        )
        self.update()

    def set_text(self, text: str) -> None:
        self.setText(text)
