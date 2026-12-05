"""Vista de descarga: URL, opciones y tarjeta de progreso."""

from __future__ import annotations

from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from ..theme import ICONS_DIR
from ..widgets.progress_card import ProgressCard

_QUALITY_MAP: dict[str, int | None] = {
    "Mejor calidad": None,
    "1080p": 1080,
    "720p": 720,
}


class DownloadView(QtWidgets.QWidget):
    start_download = QtCore.Signal(dict)
    cancel_download = QtCore.Signal()

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._output_dir: Path | None = None

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)

        url_row = QtWidgets.QHBoxLayout()
        url_row.setSpacing(8)
        self._url_field = QtWidgets.QLineEdit()
        self._url_field.setPlaceholderText("Pega la URL del episodio de Mediaset Infinity…")
        self._url_field.setObjectName("urlField")
        self._url_field.returnPressed.connect(self._emit_start)
        url_row.addWidget(self._url_field, 1)
        self._paste_btn = QtWidgets.QPushButton()
        self._paste_btn.setObjectName("iconButton")
        self._paste_btn.setIcon(QtGui.QIcon(str(ICONS_DIR / "paste.svg")))
        self._paste_btn.setToolTip("Pegar desde el portapapeles")
        self._paste_btn.clicked.connect(self._paste_url)
        url_row.addWidget(self._paste_btn)
        root.addLayout(url_row)

        folder_row = QtWidgets.QHBoxLayout()
        folder_row.setSpacing(8)
        self._folder_label = QtWidgets.QLineEdit()
        self._folder_label.setReadOnly(True)
        self._folder_label.setPlaceholderText("Carpeta de salida")
        folder_row.addWidget(self._folder_label, 1)
        self._browse_btn = QtWidgets.QPushButton("Examinar…")
        self._browse_btn.clicked.connect(self._pick_folder)
        folder_row.addWidget(self._browse_btn)
        root.addLayout(folder_row)

        opts = QtWidgets.QHBoxLayout()
        opts.setSpacing(16)
        opts.addWidget(QtWidgets.QLabel("Calidad:"))
        self._quality = QtWidgets.QComboBox()
        self._quality.addItems(list(_QUALITY_MAP))
        self._quality.setMinimumWidth(150)
        opts.addWidget(self._quality)
        opts.addStretch(1)
        root.addLayout(opts)

        self._advanced_btn = QtWidgets.QPushButton("Opciones avanzadas ▾")
        self._advanced_btn.setObjectName("ghost")
        self._advanced_btn.setCheckable(True)
        self._advanced_btn.clicked.connect(self._toggle_advanced)
        root.addWidget(self._advanced_btn)

        self._advanced_panel = QtWidgets.QWidget()
        self._advanced_panel.setVisible(False)
        panel = QtWidgets.QVBoxLayout(self._advanced_panel)
        panel.setContentsMargins(0, 8, 0, 0)
        panel.setSpacing(8)
        self._manual_pssh = QtWidgets.QLineEdit()
        self._manual_pssh.setPlaceholderText("PSSH manual (opcional)")
        panel.addWidget(self._manual_pssh)
        self._license_url = QtWidgets.QLineEdit()
        self._license_url.setPlaceholderText("URL de licencia Widevine (opcional)")
        panel.addWidget(self._license_url)
        self._default_kid = QtWidgets.QLineEdit()
        self._default_kid.setPlaceholderText("default_KID (opcional)")
        panel.addWidget(self._default_kid)
        self._key_override = QtWidgets.QPlainTextEdit()
        self._key_override.setPlaceholderText("kid:key, una por linea (opcional)")
        self._key_override.setMaximumHeight(80)
        panel.addWidget(self._key_override)
        self._license_headers = QtWidgets.QPlainTextEdit()
        self._license_headers.setPlaceholderText("Cabecera: Valor, una por linea (opcional)")
        self._license_headers.setMaximumHeight(60)
        panel.addWidget(self._license_headers)
        root.addWidget(self._advanced_panel)

        self._start_btn = QtWidgets.QPushButton("Iniciar descarga")
        self._start_btn.setObjectName("primary")
        self._start_btn.setMinimumHeight(44)
        self._start_btn.clicked.connect(self._emit_start)
        root.addWidget(self._start_btn)

        self._progress_card = ProgressCard()
        self._progress_card.cancelled.connect(self.cancel_download.emit)
        root.addWidget(self._progress_card)
        root.addStretch(1)

    # ------------------------------------------------------------------ API
    def set_output_dir(self, path: Path) -> None:
        self._output_dir = path
        self._folder_label.setText(str(path))

    def set_quality(self, name: str) -> None:
        index = self._quality.findText(name)
        if index >= 0:
            self._quality.setCurrentIndex(index)

    def set_url(self, url: str) -> None:
        self._url_field.setText(url)

    def show_progress(self, show: bool) -> None:
        self._progress_card.set_visible(show)
        self._start_btn.setVisible(not show)
        for widget in (
            self._url_field,
            self._paste_btn,
            self._browse_btn,
            self._quality,
            self._advanced_btn,
            self._advanced_panel,
        ):
            widget.setEnabled(not show)

    def set_phase(self, state: str) -> None:
        self._progress_card.set_phase(state)

    def set_percent(self, value: int | None) -> None:
        self._progress_card.set_percent(value)

    def set_speed_eta(self, speed: str, eta: str) -> None:
        self._progress_card.set_speed_eta(speed, eta)

    def show_error(self, message: str, fix: str) -> None:
        self._progress_card.show_error(message, fix)

    def set_done(self) -> None:
        self._progress_card.set_done()

    # ------------------------------------------------------------------ interno
    def _emit_start(self) -> None:
        url = self._url_field.text().strip()
        if not url:
            return
        headers = self._parse_pairs(self._license_headers.toPlainText())
        keys = self._parse_pairs(self._key_override.toPlainText(), normalize_kid=True)
        self.start_download.emit(
            {
                "url": url,
                "quality": self._quality.currentText(),
                "max_height": _QUALITY_MAP.get(self._quality.currentText()),
                "license_url": self._license_url.text().strip() or None,
                "license_headers": headers,
                "default_kid": self._default_kid.text().strip() or None,
                "pssh": self._manual_pssh.text().strip() or None,
                "key_override": keys,
            }
        )

    @staticmethod
    def _parse_pairs(raw: str, *, normalize_kid: bool = False) -> dict[str, str]:
        pairs: dict[str, str] = {}
        for line in raw.splitlines():
            line = line.strip()
            if not line or ":" not in line:
                continue
            key, value = line.split(":", 1)
            key = key.strip()
            if normalize_kid:
                key = key.replace("-", "").lower()
            pairs[key] = value.strip()
        return pairs

    def _paste_url(self) -> None:
        text = QtWidgets.QApplication.clipboard().text().strip()
        if text:
            self._url_field.setText(text)

    def _pick_folder(self) -> None:
        directory = QtWidgets.QFileDialog.getExistingDirectory(self, "Seleccionar carpeta de salida")
        if directory:
            self.set_output_dir(Path(directory))

    def _toggle_advanced(self, checked: bool) -> None:
        self._advanced_panel.setVisible(checked)
        self._advanced_btn.setText("Opciones avanzadas ▴" if checked else "Opciones avanzadas ▾")
