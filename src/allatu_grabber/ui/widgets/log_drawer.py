"""Collapsible log drawer with severity colors."""

from __future__ import annotations

from PySide6 import QtCore, QtWidgets

from ..theme import DANGER, MUTED, TEXT, WARNING

_SEVERITY_COLORS = {
    "DEBUG": MUTED,
    "INFO": TEXT,
    "WARNING": WARNING,
    "ERROR": DANGER,
    "CRITICAL": DANGER,
}


class LogDrawer(QtWidgets.QWidget):
    """A collapsible drawer that displays structured log lines."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("logDrawer")
        self._collapsed = False
        self._max_lines = 2000

        self._layout = QtWidgets.QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

        self._toggle = QtWidgets.QPushButton("Registros")
        self._toggle.setObjectName("logToggle")
        self._toggle.setCheckable(True)
        self._toggle.setChecked(False)
        self._toggle.clicked.connect(self._on_toggled)
        self._layout.addWidget(self._toggle)

        self._body = QtWidgets.QWidget()
        body_layout = QtWidgets.QVBoxLayout(self._body)
        body_layout.setContentsMargins(10, 8, 10, 8)
        body_layout.setSpacing(2)

        self._log = QtWidgets.QPlainTextEdit()
        self._log.setObjectName("logEdit")
        self._log.setReadOnly(True)
        self._log.setMaximumBlockCount(self._max_lines)
        body_layout.addWidget(self._log)

        self._layout.addWidget(self._body)
        self.setMinimumHeight(0)
        self._toggle.setMinimumHeight(30)
        self._toggle.setMaximumHeight(30)

    def _on_toggled(self, checked: bool) -> None:
        self._collapsed = not checked
        self._body.setVisible(not self._collapsed)
        self._toggle.setText("Ocultar registros" if not self._collapsed else "Registros")

    def append(self, message: str, level: str = "INFO") -> None:
        color = _SEVERITY_COLORS.get(level.upper(), TEXT)
        timestamp = QtCore.QDateTime.currentDateTime().toString("HH:mm:ss")
        html = (
            f'<span style="color:#8B939E">[{timestamp}]</span> '
            f'<span style="color:{color};font-weight:600">[{level}]</span> '
            f'<span style="color:#E6E8EB">{self._escape(message)}</span>'
        )
        self._log.appendHtml(html)

    def clear(self) -> None:
        self._log.clear()

    @staticmethod
    def _escape(text: str) -> str:
        return (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )

    def set_collapsed(self, collapsed: bool) -> None:
        self._toggle.setChecked(not collapsed)
        self._on_toggled(not collapsed)
