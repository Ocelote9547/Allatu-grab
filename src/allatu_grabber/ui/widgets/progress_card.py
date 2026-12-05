"""Download progress card showing phase, percentage, speed, ETA and Cancel."""

from __future__ import annotations

from PySide6 import QtCore, QtWidgets

from ..theme import ACCENT, BORDER, MUTED

_PHASE_LABELS = {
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
    """A card that reports the current download phase and progress."""

    cancelled = QtCore.Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self.setStyleSheet(
            f"QFrame#card {{ background: #161A20; border: 1px solid {BORDER}; border-radius: 12px; }}"
        )
        self._visible = False

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        # Header row: phase label + cancel
        header = QtWidgets.QHBoxLayout()
        header.setSpacing(10)
        self._phase_label = QtWidgets.QLabel("—")
        self._phase_label.setStyleSheet("color: #E6E8EB; font-size: 14px; font-weight: 700;")
        header.addWidget(self._phase_label)
        header.addStretch(1)
        self._cancel_btn = QtWidgets.QPushButton("Cancelar")
        self._cancel_btn.setObjectName("danger")
        self._cancel_btn.setMinimumHeight(32)
        self._cancel_btn.clicked.connect(self.cancelled.emit)
        header.addWidget(self._cancel_btn)
        layout.addLayout(header)

        # Progress bar
        self._progress = QtWidgets.QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._progress.setTextVisible(True)
        self._progress.setStyleSheet(
            f"QProgressBar {{ background: #161A20; border: 1px solid #2A3038; "
            f"border-radius: 10px; color: #E6E8EB; font-size: 12px; min-height: 16px; max-height: 16px; }}"
            f"QProgressBar::chunk {{ background: {ACCENT}; border-radius: 9px; }}"
        )
        layout.addWidget(self._progress)

        # Details row: speed + ETA
        details = QtWidgets.QHBoxLayout()
        details.setSpacing(24)
        self._speed_label = QtWidgets.QLabel("Velocidad: —")
        self._speed_label.setStyleSheet(f"color: {MUTED}; font-size: 12px;")
        self._eta_label = QtWidgets.QLabel("ETA: —")
        self._eta_label.setStyleSheet(f"color: {MUTED}; font-size: 12px;")
        details.addWidget(self._speed_label)
        details.addWidget(self._eta_label)
        details.addStretch(1)
        layout.addLayout(details)

        # Error chip (hidden by default)
        self._error_chip = QtWidgets.QLabel()
        self._error_chip.setVisible(False)
        self._error_chip.setStyleSheet(
            "QLabel { background: rgba(239, 68, 68, 0.12); border: 1px solid rgba(239, 68, 68, 0.35); "
            "border-radius: 10px; color: #EF4444; font-size: 12px; font-weight: 600; padding: 6px 10px; }"
        )
        layout.addWidget(self._error_chip)

        self.hide()

    def set_visible(self, visible: bool) -> None:
        self._visible = visible
        if visible:
            self.show()
        else:
            self.hide()
            self._error_chip.setVisible(False)
            self._progress.setValue(0)
            self._phase_label.setText("—")
            self._speed_label.setText("Velocidad: —")
            self._eta_label.setText("ETA: —")

    def set_phase(self, state: str) -> None:
        label = _PHASE_LABELS.get(state, state)
        self._phase_label.setText(label)

    def set_progress(self, value: int) -> None:
        self._progress.setValue(max(0, min(100, value)))

    def set_busy(self, busy: bool) -> None:
        """Show an indeterminate busy state while no percentage is available."""
        if busy:
            self._progress.setRange(0, 0)
        else:
            self._progress.setRange(0, 100)

    def set_speed_eta(self, speed: str, eta: str) -> None:
        self._speed_label.setText(f"Velocidad: {speed}")
        self._eta_label.setText(f"ETA: {eta}")

    def show_error(self, message: str, fix: str) -> None:
        self._error_chip.setText(f"{message}  |  Solución: {fix}")
        self._error_chip.setVisible(True)

    def set_done(self) -> None:
        self._progress.setRange(0, 100)
        self._progress.setValue(100)
        self._phase_label.setText("Completado")
        self._cancel_btn.setVisible(False)
