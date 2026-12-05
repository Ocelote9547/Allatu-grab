"""Settings view: cookies, .wvd, output template, retention, webhook, tray."""

from __future__ import annotations

from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from ..widgets.status_chip import StatusChip


class SettingsView(QtWidgets.QWidget):
    """Application settings view."""

    # Emitted when a setting changes. Payload keys mirror config.Settings fields.
    setting_changed = QtCore.Signal(str, object)
    cookies_import_requested = QtCore.Signal()
    wvd_browse_requested = QtCore.Signal()
    output_dir_browse_requested = QtCore.Signal()
    validate_cookies_requested = QtCore.Signal(str)  # path

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)
        root.setAlignment(QtCore.Qt.AlignTop)

        # ---- Cookies
        root.addWidget(self._section_label("Cookies de sesión"))
        ck_row = QtWidgets.QHBoxLayout()
        ck_row.setSpacing(8)
        self._cookies_path = QtWidgets.QLineEdit()
        self._cookies_path.setPlaceholderText("Ruta a cookies.txt (formato Netscape)")
        self._cookies_path.setReadOnly(True)
        ck_row.addWidget(self._cookies_path, 1)
        self._ck_import = QtWidgets.QPushButton("Importar cookies…")
        self._ck_import.clicked.connect(self.cookies_import_requested.emit)
        ck_row.addWidget(self._ck_import)
        self._ck_validate = QtWidgets.QPushButton("Validar sesión")
        self._ck_validate.setObjectName("iconButton")
        self._ck_validate.setIcon(QtGui.QIcon(":/icons/refresh.svg"))
        self._ck_validate.setToolTip("Validar sesión actual con las cookies")
        self._ck_validate.clicked.connect(lambda: self.validate_cookies_requested.emit(self._cookies_path.text()))
        ck_row.addWidget(self._ck_validate)
        root.addLayout(ck_row)

        self._ck_chip = StatusChip("muted", "Sin validar")
        root.addWidget(self._ck_chip)

        # ---- .wvd
        root.addWidget(self._section_label("Dispositivo Widevine (.wvd)"))
        wvd_row = QtWidgets.QHBoxLayout()
        wvd_row.setSpacing(8)
        self._wvd_path = QtWidgets.QLineEdit()
        self._wvd_path.setPlaceholderText("Ruta a device.wvd")
        self._wvd_path.setReadOnly(True)
        wvd_row.addWidget(self._wvd_path, 1)
        self._wvd_browse = QtWidgets.QPushButton("Examinar…")
        self._wvd_browse.clicked.connect(self.wvd_browse_requested.emit)
        wvd_row.addWidget(self._wvd_browse)
        root.addLayout(wvd_row)

        # ---- Output template
        root.addWidget(self._section_label("Plantilla de nombre de archivo"))
        self._output_template = QtWidgets.QLineEdit()
        self._output_template.setPlaceholderText("AllaTu_{date}_{slug}")
        self._output_template.textChanged.connect(
            lambda t: self.setting_changed.emit("output_template", t)
        )
        root.addWidget(self._output_template)

        # ---- Retention
        ret_row = QtWidgets.QHBoxLayout()
        ret_row.setSpacing(8)
        ret_row.addWidget(QtWidgets.QLabel("Retención (días):"))
        self._retention = QtWidgets.QSpinBox()
        self._retention.setRange(0, 365)
        self._retention.setValue(30)
        self._retention.valueChanged.connect(
            lambda v: self.setting_changed.emit("retention_days", v)
        )
        ret_row.addWidget(self._retention)
        ret_row.addStretch(1)
        root.addLayout(ret_row)

        # ---- Webhook
        root.addWidget(self._section_label("Webhook (notificaciones)"))
        self._webhook_url = QtWidgets.QLineEdit()
        self._webhook_url.setPlaceholderText("https://tuservidor/webhook")
        self._webhook_url.textChanged.connect(
            lambda t: self.setting_changed.emit("webhook_url", t)
        )
        root.addWidget(self._webhook_url)

        # ---- Start minimized to tray
        self._tray_chk = QtWidgets.QCheckBox("Iniciar minimizado en la bandeja del sistema")
        self._tray_chk.stateChanged.connect(
            lambda s: self.setting_changed.emit("start_minimized_to_tray", s == QtCore.Qt.Checked)
        )
        root.addWidget(self._tray_chk)

        root.addStretch(1)

    # ------------------------------------------------------------------ public API
    def set_cookies_path(self, path: Path | None) -> None:
        self._cookies_path.setText(str(path) if path else "")

    def set_wvd_path(self, path: Path | None) -> None:
        self._wvd_path.setText(str(path) if path else "")

    def set_output_template(self, template: str) -> None:
        blocker = QtCore.QSignalBlocker(self._output_template)
        self._output_template.setText(template)
        del blocker

    def set_retention(self, days: int) -> None:
        blocker = QtCore.QSignalBlocker(self._retention)
        self._retention.setValue(days)
        del blocker

    def set_webhook_url(self, url: str) -> None:
        blocker = QtCore.QSignalBlocker(self._webhook_url)
        self._webhook_url.setText(url)
        del blocker

    def set_start_minimized_to_tray(self, enabled: bool) -> None:
        blocker = QtCore.QSignalBlocker(self._tray_chk)
        self._tray_chk.setChecked(enabled)
        del blocker

    def set_cookie_validation(self, ok: bool, message: str) -> None:
        severity = "ok" if ok else "error"
        self._ck_chip.set_severity(severity)
        self._ck_chip.set_text(message)

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _section_label(text: str) -> QtWidgets.QLabel:
        label = QtWidgets.QLabel(text)
        label.setStyleSheet("color: #8B939E; font-size: 11px; font-weight: 700; letter-spacing: 0.5px; margin-top: 6px;")
        return label
