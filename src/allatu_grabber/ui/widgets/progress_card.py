"""Tarjeta de progreso: fase, porcentaje, velocidad, ETA y cancelar."""

from __future__ import annotations

from PySide6 import QtCore, QtWidgets

from ..theme import ACCENT, BORDER, MUTED

_PHASES = {
    "queued": "En cola",
    "resolving": "Resolviendo episodio",
    "downloading": "Descargando",
    "keys": "Obteniendo claves",
    "decrypting": "Descifrando",
    "remuxing": "Remuxando",
    "verifying": "Verificando",
    "done": "Completado",
    "failed": "Error",
    "cancelled": "Cancelado",
}


class ProgressCard(QtWidgets.QFrame):
    cancelled = QtCore.Signal()

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self.setStyleSheet(
            f"QFrame#card {{ background: #161A20; border: 1px solid {BORDER}; border-radius: 12px; }}"
        )
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        header = QtWidgets.QHBoxLayout()
        self._phase = QtWidgets.QLabel("—")
        self._phase.setStyleSheet("color: #E6E8EB; font-size: 14px; font-weight: 700;")
        header.addWidget(self._phase)
        header.addStretch(1)
        self._cancel = QtWidgets.QPushButton("Cancelar")
        self._cancel.setObjectName("danger")
        self._cancel.clicked.connect(self.cancelled.emit)
        header.addWidget(self._cancel)
        layout.addLayout(header)

        self._bar = QtWidgets.QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setValue(0)
        self._bar.setStyleSheet(
            f"QProgressBar {{ background: #0F1115; border: 1px solid {BORDER}; border-radius: 9px;"
            f" color: #E6E8EB; font-size: 11px; min-height: 16px; max-height: 16px; }}"
            f" QProgressBar::chunk {{ background: {ACCENT}; border-radius: 8px; }}"
        )
        layout.addWidget(self._bar)

        details = QtWidgets.QHBoxLayout()
        details.setSpacing(24)
        self._speed = QtWidgets.QLabel("Velocidad: —")
        self._eta = QtWidgets.QLabel("ETA: —")
        for label in (self._speed, self._eta):
            label.setStyleSheet(f"color: {MUTED}; font-size: 12px;")
            details.addWidget(label)
        details.addStretch(1)
        layout.addLayout(details)

        self._error = QtWidgets.QLabel()
        self._error.setWordWrap(True)
        self._error.setVisible(False)
        self._error.setStyleSheet(
            "QLabel { background: rgba(239,68,68,0.12); border: 1px solid rgba(239,68,68,0.35);"
            " border-radius: 10px; color: #EF4444; font-size: 12px; font-weight: 600; padding: 6px 10px; }"
        )
        layout.addWidget(self._error)
        self.hide()

    def set_visible(self, visible: bool) -> None:
        if visible:
            self._bar.setRange(0, 100)
            self._bar.setValue(0)
            self._phase.setText("—")
            self._speed.setText("Velocidad: —")
            self._eta.setText("ETA: —")
            self._error.setVisible(False)
            self._cancel.setVisible(True)
            self.show()
        else:
            self.hide()

    def set_phase(self, state: str) -> None:
        self._phase.setText(_PHASES.get(state, state))

    def set_percent(self, value: int | None) -> None:
        if value is None:
            self._bar.setRange(0, 0)
        else:
            self._bar.setRange(0, 100)
            self._bar.setValue(max(0, min(100, value)))

    def set_speed_eta(self, speed: str, eta: str) -> None:
        self._speed.setText(f"Velocidad: {speed}")
        self._eta.setText(f"ETA: {eta}")

    def show_error(self, message: str, fix: str) -> None:
        self._error.setText(f"{message}\nSolución: {fix}")
        self._error.setVisible(True)
        self._cancel.setVisible(False)

    def set_done(self) -> None:
        self._bar.setRange(0, 100)
        self._bar.setValue(100)
        self._phase.setText("Completado")
        self._cancel.setVisible(False)
