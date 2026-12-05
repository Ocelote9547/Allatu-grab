"""Vista de ajustes: cookies, .wvd, plantilla, retención, webhook y bandeja."""

from __future__ import annotations

from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from ..theme import ICONS_DIR
from ..widgets.status_chip import StatusChip
from ..widgets.switch import ToggleSwitch


class SettingsView(QtWidgets.QWidget):
    setting_changed = QtCore.Signal(str, object)
    cookies_import_requested = QtCore.Signal()
    wvd_browse_requested = QtCore.Signal()
    output_dir_browse_requested = QtCore.Signal()
    validate_cookies_requested = QtCore.Signal(str)

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)
        root.setAlignment(QtCore.Qt.AlignTop)

        root.addWidget(self._label("Cookies de sesión"))
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(8)
        self._cookies = QtWidgets.QLineEdit()
        self._cookies.setReadOnly(True)
        self._cookies.setPlaceholderText("Ruta a cookies.txt (formato Netscape)")
        row.addWidget(self._cookies, 1)
        import_btn = QtWidgets.QPushButton("Importar cookies…")
        import_btn.clicked.connect(self.cookies_import_requested.emit)
        row.addWidget(import_btn)
        validate_btn = QtWidgets.QPushButton()
        validate_btn.setObjectName("iconButton")
        validate_btn.setIcon(QtGui.QIcon(str(ICONS_DIR / "refresh.svg")))
        validate_btn.setToolTip("Validar la sesión actual")
        validate_btn.clicked.connect(
            lambda: self.validate_cookies_requested.emit(self._cookies.text())
        )
        row.addWidget(validate_btn)
        root.addLayout(row)
        self._chip = StatusChip("muted", "Sin validar")
        root.addWidget(self._chip)

        root.addWidget(self._label("Dispositivo Widevine (.wvd)"))
        wvd = QtWidgets.QHBoxLayout()
        wvd.setSpacing(8)
        self._wvd = QtWidgets.QLineEdit()
        self._wvd.setReadOnly(True)
        self._wvd.setPlaceholderText("Ruta a device.wvd")
        wvd.addWidget(self._wvd, 1)
        wvd_btn = QtWidgets.QPushButton("Examinar…")
        wvd_btn.clicked.connect(self.wvd_browse_requested.emit)
        wvd.addWidget(wvd_btn)
        root.addLayout(wvd)

        root.addWidget(self._label("Carpeta de salida"))
        out = QtWidgets.QHBoxLayout()
        out.setSpacing(8)
        self._out = QtWidgets.QLineEdit()
        self._out.setReadOnly(True)
        out.addWidget(self._out, 1)
        out_btn = QtWidgets.QPushButton("Examinar…")
        out_btn.clicked.connect(self.output_dir_browse_requested.emit)
        out.addWidget(out_btn)
        root.addLayout(out)

        root.addWidget(self._label("Plantilla de nombre (requiere {slug})"))
        self._template = QtWidgets.QLineEdit()
        self._template.setPlaceholderText("AllaTu_{date}_{slug}")
        self._template.textChanged.connect(
            lambda text: self.setting_changed.emit("output_template", text)
        )
        root.addWidget(self._template)

        ret = QtWidgets.QHBoxLayout()
        ret.setSpacing(8)
        ret.addWidget(QtWidgets.QLabel("Retención (días):"))
        self._retention = QtWidgets.QSpinBox()
        self._retention.setRange(0, 365)
        self._retention.valueChanged.connect(lambda value: self.setting_changed.emit("retention_days", value))
        ret.addWidget(self._retention)
        ret.addStretch(1)
        root.addLayout(ret)

        root.addWidget(self._label("Webhook"))
        self._webhook = QtWidgets.QLineEdit()
        self._webhook.setPlaceholderText("https://tuservidor/webhook")
        self._webhook.textChanged.connect(lambda text: self.setting_changed.emit("webhook_url", text))
        root.addWidget(self._webhook)

        tray = QtWidgets.QHBoxLayout()
        tray.setSpacing(12)
        self._tray = ToggleSwitch()
        self._tray.toggled.connect(lambda value: self.setting_changed.emit("start_minimized_to_tray", value))
        tray.addWidget(self._tray)
        tray.addWidget(QtWidgets.QLabel("Iniciar minimizado en la bandeja"))
        tray.addStretch(1)
        root.addLayout(tray)
        root.addStretch(1)

    # ------------------------------------------------------------------ API
    def load_from(self, settings: object) -> None:
        self._cookies.setText(str(getattr(settings, "cookies_path", "")))
        self._wvd.setText(str(getattr(settings, "wvd_path", "")))
        self._out.setText(str(getattr(settings, "output_dir", "")))
        for widget, value in (
            (self._template, getattr(settings, "output_template", "")),
            (self._webhook, getattr(settings, "webhook_url", "")),
        ):
            widget.blockSignals(True)
            widget.setText(value)
            widget.blockSignals(False)
        self._retention.blockSignals(True)
        self._retention.setValue(int(getattr(settings, "retention_days", 30)))
        self._retention.blockSignals(False)
        self._tray.blockSignals(True)
        self._tray.setChecked(bool(getattr(settings, "start_minimized_to_tray", False)))
        self._tray.blockSignals(False)

    def set_cookie_validation(self, ok: bool, message: str) -> None:
        self._chip.set_severity("ok" if ok else "error")
        self._chip.set_text(message)

    def set_paths(self, cookies: Path, wvd: Path, output: Path) -> None:
        self._cookies.setText(str(cookies))
        self._wvd.setText(str(wvd))
        self._out.setText(str(output))

    @staticmethod
    def _label(text: str) -> QtWidgets.QLabel:
        label = QtWidgets.QLabel(text)
        label.setStyleSheet("color: #8B939E; font-size: 11px; font-weight: 700; margin-top: 6px;")
        return label
