"""Download view: URL input, options, and download progress card."""

from __future__ import annotations

from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from ..widgets.progress_card import ProgressCard


class DownloadView(QtWidgets.QWidget):
    """View for downloading a single episode by URL."""

    # Emitted when the user requests a download. Payload:
    # {"url": str, "output_dir": Path, "quality": str, "license_url": str,
    #  "default_kid": str, "key_override": dict}
    start_download = QtCore.Signal(dict)
    cancel_download = QtCore.Signal()
    output_dir_changed = QtCore.Signal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)

        # ---- URL row
        url_row = QtWidgets.QHBoxLayout()
        url_row.setSpacing(8)
        self._url_field = QtWidgets.QLineEdit()
        self._url_field.setPlaceholderText("Pega la URL del episodio de Mediaset Infinity…")
        self._url_field.setObjectName("urlField")
        self._url_field.returnPressed.connect(self._emit_start)
        url_row.addWidget(self._url_field, 1)

        self._paste_btn = QtWidgets.QPushButton()
        self._paste_btn.setObjectName("iconButton")
        self._paste_btn.setIcon(QtGui.QIcon(":/icons/paste.svg"))
        self._paste_btn.setToolTip("Pegar desde el portapapeles")
        self._paste_btn.clicked.connect(self._paste_url)
        url_row.addWidget(self._paste_btn)
        root.addLayout(url_row)

        # ---- Folder row
        folder_row = QtWidgets.QHBoxLayout()
        folder_row.setSpacing(8)
        self._folder_label = QtWidgets.QLineEdit()
        self._folder_label.setPlaceholderText("Carpeta de salida")
        self._folder_label.setReadOnly(True)
        folder_row.addWidget(self._folder_label, 1)
        self._browse_btn = QtWidgets.QPushButton("Examinar…")
        self._browse_btn.clicked.connect(self._pick_folder)
        folder_row.addWidget(self._browse_btn)
        root.addLayout(folder_row)

        # ---- Options row
        opts = QtWidgets.QHBoxLayout()
        opts.setSpacing(16)
        self._quality = QtWidgets.QComboBox()
        self._quality.addItems(["Mejor calidad", "1080p", "720p"])
        self._quality.setMinimumWidth(140)
        opts.addWidget(QtWidgets.QLabel("Calidad:"))
        opts.addWidget(self._quality)
        opts.addStretch(1)
        root.addLayout(opts)

        # ---- Advanced disclosure
        self._advanced_btn = QtWidgets.QPushButton("Opciones avanzadas ▾")
        self._advanced_btn.setObjectName("ghost")
        self._advanced_btn.setCheckable(True)
        self._advanced_btn.setChecked(False)
        self._advanced_btn.clicked.connect(self._toggle_advanced)
        root.addWidget(self._advanced_btn)

        self._advanced_panel = QtWidgets.QWidget()
        self._advanced_panel.setVisible(False)
        apanel = QtWidgets.QVBoxLayout(self._advanced_panel)
        apanel.setContentsMargins(0, 8, 0, 0)
        apanel.setSpacing(8)

        self._manual_pssh = QtWidgets.QLineEdit()
        self._manual_pssh.setPlaceholderText("PSSH manual (sobrescribe el del manifiesto, opcional)")
        apanel.addWidget(self._manual_pssh)

        self._license_url = QtWidgets.QLineEdit()
        self._license_url.setPlaceholderText("URL de licencia Widevine (opcional)")
        apanel.addWidget(self._license_url)

        self._default_kid = QtWidgets.QLineEdit()
        self._default_kid.setPlaceholderText("default_KID (opcional, ej. a7e61c37…)")
        apanel.addWidget(self._default_kid)

        self._key_override = QtWidgets.QPlainTextEdit()
        self._key_override.setPlaceholderText("kid:key  (una por línea, opcional)")
        self._key_override.setMaximumHeight(80)
        apanel.addWidget(self._key_override)

        self._license_headers = QtWidgets.QPlainTextEdit()
        self._license_headers.setPlaceholderText("Cabeceras: Clave: Valor  (una por línea, opcional)")
        self._license_headers.setMaximumHeight(60)
        apanel.addWidget(self._license_headers)

        root.addWidget(self._advanced_panel)

        # ---- Start button
        self._start_btn = QtWidgets.QPushButton("Iniciar descarga")
        self._start_btn.setObjectName("primary")
        self._start_btn.setMinimumHeight(44)
        self._start_btn.clicked.connect(self._emit_start)
        root.addWidget(self._start_btn)

        # ---- Progress card
        self._progress_card = ProgressCard()
        root.addWidget(self._progress_card)
        root.addStretch(1)

        self._output_dir: Path | None = None

    # ------------------------------------------------------------------ public API for the window
    def set_output_dir(self, path: Path) -> None:
        self._output_dir = path
        self._folder_label.setText(str(path))

    def show_progress(self, show: bool) -> None:
        self._progress_card.set_visible(show)
        self._start_btn.setVisible(not show)
        self._url_field.setEnabled(not show)
        self._paste_btn.setEnabled(not show)
        self._browse_btn.setEnabled(not show)
        self._quality.setEnabled(not show)
        self._advanced_btn.setEnabled(not show)
        self._advanced_panel.setEnabled(not show)

    def set_phase(self, state: str) -> None:
        self._progress_card.set_phase(state)

    def set_progress(self, value: int) -> None:
        self._progress_card.set_progress(value)

    def set_busy(self, busy: bool) -> None:
        self._progress_card.set_busy(busy)

    def set_speed_eta(self, speed: str, eta: str) -> None:
        self._progress_card.set_speed_eta(speed, eta)

    def show_error(self, message: str, fix: str) -> None:
        self._progress_card.show_error(message, fix)

    def set_done(self) -> None:
        self._progress_card.set_done()

    # ------------------------------------------------------------------ internal
    def _emit_start(self) -> None:
        url = self._url_field.text().strip()
        if not url:
            return
        key_override: dict[str, str] = {}
        raw = self._key_override.toPlainText().strip()
        if raw:
            for line in raw.splitlines():
                line = line.strip()
                if not line or ":" not in line:
                    continue
                kid, key = line.split(":", 1)
                key_override[kid.strip().replace("-", "").lower()] = key.strip()
        headers: dict[str, str] = {}
        raw_headers = self._license_headers.toPlainText().strip()
        if raw_headers:
            for line in raw_headers.splitlines():
                line = line.strip()
                if not line or ":" not in line:
                    continue
                k, v = line.split(":", 1)
                headers[k.strip()] = v.strip()
        self.start_download.emit(
            {
                "url": url,
                "output_dir": self._output_dir,
                "quality": self._quality.currentText(),
                "license_url": self._license_url.text().strip() or None,
                "default_kid": self._default_kid.text().strip() or None,
                "key_override": key_override,
                "pssh": self._manual_pssh.text().strip() or None,
                "license_headers": headers,
            }
        )

    def _paste_url(self) -> None:
        clipboard = QtWidgets.QApplication.clipboard()
        text = clipboard.text().strip()
        if text:
            self._url_field.setText(text)

    def _pick_folder(self) -> None:
        directory = QtWidgets.QFileDialog.getExistingDirectory(self, "Seleccionar carpeta de salida")
        if directory:
            path = Path(directory)
            self.set_output_dir(path)
            self.output_dir_changed.emit(path)

    def _toggle_advanced(self, checked: bool) -> None:
        self._advanced_panel.setVisible(checked)
        self._advanced_btn.setText("Opciones avanzadas ▴" if checked else "Opciones avanzadas ▾")
