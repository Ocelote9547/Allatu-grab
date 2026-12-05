"""Interruptor compacto con estado marcado/desmarcado."""

from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets

from ..theme import ACCENT, BORDER, SURFACE_2


class ToggleSwitch(QtWidgets.QAbstractButton):
    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setFixedSize(44, 24)

    def paintEvent(self, event: QtGui.QPaintEvent) -> None:  # noqa: N802
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        track = ACCENT if self.isChecked() else SURFACE_2
        painter.setPen(QtGui.QPen(QtGui.QColor(BORDER), 1))
        painter.setBrush(QtGui.QColor(track))
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 12, 12)
        radius = 9
        x = 24 if self.isChecked() else 3
        painter.setBrush(QtGui.QColor("#FFFFFF"))
        painter.setPen(QtCore.Qt.NoPen)
        painter.drawEllipse(QtCore.QRectF(x, 3, radius * 2, radius * 2))
