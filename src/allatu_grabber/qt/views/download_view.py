"""Download view: URL input, options, progress card, cancel."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..widgets import Chip, DangerButton, PrimaryButton, SecondaryButton


class DownloadView(QWidget):
    """Single-episode download view.

    Emits:
        start_download(str url, str output_dir, dict options)
        cancel_download()
    """

    start_download = Signal(str, str, dict)
    cancel_download = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._build_ui()
        self._reset_progress()

    # ------------------------------------------------------------------ build
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        container = QWidget()
        container.setObjectName("Surface")
        container_lay = QVBoxLayout(container)
        container_lay.setContentsMargins(22, 22, 22, 22)
        container_lay.setSpacing(18)

        # ----- URL row -----
        url_label = QLabel("URL del episodio")
        url_label.setObjectName("SectionLabel")
        container_lay.addWidget(url_label)

        url_lay = QHBoxLayout()
        url_lay.setSpacing(10)
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText(
            "https://www.mediasetinfinity.es/programas-tv/alla-tu/2026/episodios/"
            "programa-282-40_020825705/player/"
        )
        self.url_edit.setClearButtonEnabled(True)
        paste_btn = SecondaryButton("Pegar")
        paste_btn.setFixedWidth(90)
        paste_btn.clicked.connect(self._paste)
        url_lay.addWidget(self.url_edit, 1)
        url_lay.addWidget(paste_btn)
        container_lay.addLayout(url_lay)

        # ----- folder row -----
        folder_label = QLabel("Guardar en")
        folder_label.setObjectName("SectionLabel")
        container_lay.addWidget(folder_label)

        folder_lay = QHBoxLayout()
        folder_lay.setSpacing(10)
        self.folder_edit = QLineEdit()
        self.folder_edit.setPlaceholderText("Carpeta de salida...")
        self.folder_edit.setReadOnly(True)
        browse_btn = SecondaryButton("Elegir carpeta")
        browse_btn.setFixedWidth(140)
        browse_btn.clicked.connect(self._pick_folder)
        folder_lay.addWidget(self.folder_edit, 1)
        folder_lay.addWidget(browse_btn)
        container_lay.addLayout(folder_lay)

        # ----- quality row -----
        quality_label = QLabel("Preferencias")
        quality_label.setObjectName("SectionLabel")
        container_lay.addWidget(quality_label)

        qual_lay = QHBoxLayout()
        qual_lay.setSpacing(10)
        qual_lay.addWidget(QLabel("Calidad:"))
        self.quality_combo = QComboBox()
        self.quality_combo.addItems(["Best", "1080p", "720p"])
        self.quality_combo.setFixedWidth(130)
        qual_lay.addWidget(self.quality_combo)
        qual_lay.addStretch(1)
        container_lay.addLayout(qual_lay)

        # ----- advanced disclosure -----
        self.advanced_btn = QPushButton("Opciones avanzadas  ▾")
        self.advanced_btn.setCheckable(True)
        self.advanced_btn.setChecked(False)
        self.advanced_btn.setObjectName("Secondary")
        self.advanced_btn.toggled.connect(self._toggle_advanced)

        self.advanced_frame = QFrame()
        self.advanced_frame.setObjectName("Card")
        adv_lay = QVBoxLayout(self.advanced_frame)
        adv_lay.setContentsMargins(18, 16, 18, 16)
        adv_lay.setSpacing(12)

        pssh_lay = QHBoxLayout()
        pssh_lay.addWidget(QLabel("PSSH:"))
        self.pssh_edit = QLineEdit()
        self.pssh_edit.setPlaceholderText("PSSH manual (opcional)")
        pssh_lay.addWidget(self.pssh_edit)
        adv_lay.addLayout(pssh_lay)

        lic_lay = QHBoxLayout()
        lic_lay.addWidget(QLabel("URL de licencia:"))
        self.license_edit = QLineEdit()
        self.license_edit.setPlaceholderText("https://.../license/widevine")
        lic_lay.addWidget(self.license_edit)
        adv_lay.addLayout(lic_lay)

        hdr_lay = QHBoxLayout()
        hdr_lay.addWidget(QLabel("Cabeceras:"))
        self.headers_edit = QLineEdit()
        self.headers_edit.setPlaceholderText("Clave: Valor, ...")
        hdr_lay.addWidget(self.headers_edit)
        adv_lay.addLayout(hdr_lay)

        self.advanced_frame.hide()
        container_lay.addWidget(self.advanced_btn)
        container_lay.addWidget(self.advanced_frame)

        # ----- download button -----
        self.download_btn = PrimaryButton("Descargar episodio")
        self.download_btn.setFixedHeight(52)
        self.download_btn.clicked.connect(self._emit_start)
        container_lay.addWidget(self.download_btn)

        # ----- status chip -----
        self.status = Chip("", "muted")
        container_lay.addWidget(self.status)

        container_lay.addStretch(1)
        scroll.setWidget(container)
        root.addWidget(scroll)

        # ----- progress card -----
        self.progress_card = QFrame()
        self.progress_card.setObjectName("Card")
        pc_lay = QVBoxLayout(self.progress_card)
        pc_lay.setContentsMargins(22, 18, 22, 18)
        pc_lay.setSpacing(12)

        self.phase_lbl = QLabel("Esperando...")
        self.phase_lbl.setObjectName("Value")

        self.meta_lbl = QLabel("")
        self.meta_lbl.setObjectName("Muted")

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setProperty("phase", "normal")

        self.speed_lbl = QLabel("")
        self.speed_lbl.setObjectName("Muted")
        self.speed_lbl.setAlignment(Qt.AlignRight)

        btn_lay = QHBoxLayout()
        btn_lay.addStretch(1)
        self.cancel_btn = DangerButton("Cancelar")
        self.cancel_btn.setFixedWidth(110)
        self.cancel_btn.clicked.connect(self.cancel_download.emit)
        btn_lay.addWidget(self.cancel_btn)

        pc_lay.addWidget(self.phase_lbl)
        pc_lay.addWidget(self.meta_lbl)
        pc_lay.addWidget(self.progress)
        pc_lay.addWidget(self.speed_lbl)
        pc_lay.addLayout(btn_lay)

        self.progress_card.hide()
        root.addWidget(self.progress_card)

    # ------------------------------------------------------------------ slots
    def _toggle_advanced(self, checked: bool) -> None:
        self.advanced_frame.setVisible(checked)
        self.advanced_btn.setText(
            "Opciones avanzadas  ▴" if checked else "Opciones avanzadas  ▾"
        )

    def _paste(self) -> None:
        clipboard = self.clipboard()
        text = clipboard.text()
        if text:
            self.url_edit.setText(text)

    def _pick_folder(self) -> None:
        start = str(Path.home())
        folder = QFileDialog.getExistingDirectory(
            self, "Seleccionar carpeta de salida", start
        )
        if folder:
            self.folder_edit.setText(folder)

    def _emit_start(self) -> None:
        url = self.url_edit.text().strip()
        if not url:
            self.status.setText("Introduce una URL del episodio.")
            self.status.setProperty("severity", "warning")
            self.status.style().unpolish(self.status)
            self.status.style().polish(self.status)
            self.status.show()
            return
        output_dir = (
            self.folder_edit.text().strip()
            or str(Path.home() / "Downloads" / "allatu")
        )
        options = {
            "quality": self.quality_combo.currentText(),
            "pssh": self.pssh_edit.text().strip() or None,
            "license_url": self.license_edit.text().strip() or None,
            "headers": self.headers_edit.text().strip() or None,
        }
        self.start_download.emit(url, output_dir, options)

    # ------------------------------------------------------------------ progress control
    def _reset_progress(self) -> None:
        self.progress_card.hide()
        self.progress.setValue(0)
        self.phase_lbl.setText("")
        self.meta_lbl.setText("")
        self.speed_lbl.setText("")
        self.download_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)

    def start_job(self) -> None:
        self.download_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.progress_card.show()
        self.progress.setValue(0)
        self.status.hide()
        self.phase_lbl.setText("Iniciando...")
        self.meta_lbl.setText("")

    def set_phase(self, phase: str, percent: float | None, message: str) -> None:
        self.phase_lbl.setText(phase)
        if message:
            self.meta_lbl.setText(message)
        if percent is not None:
            self.progress.setValue(int(percent))
        # map phase to color
        prop = "normal"
        low = phase.lower()
        if any(k in low for k in ("done", "verifying", "finalizada")):
            prop = "success"
        elif any(k in low for k in ("error", "cancel", "fall")):
            prop = "danger"
        elif any(k in low for k in ("keys", "decrypt", "remux", "descifr")):
            prop = "warning"
        self.progress.setProperty("phase", prop)
        self.progress.style().unpolish(self.progress)
        self.progress.style().polish(self.progress)

    def set_speed_eta(self, speed: str, eta: str) -> None:
        parts = [p for p in (speed, eta) if p]
        self.speed_lbl.setText("   |   ".join(parts))

    def finish_job(self, ok: bool, message: str) -> None:
        self.download_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        if ok:
            self.progress.setValue(100)
            self.phase_lbl.setText("Completado")
            self.status.setText("Descarga completada.")
            self.status.setProperty("severity", "success")
        else:
            self.phase_lbl.setText("Falló")
            self.status.setText(message)
            self.status.setProperty("severity", "error")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.show()

    def show_error(self, title: str, message: str, fix: str | None = None) -> None:
        self.status.setText(f"{title}: {message}")
        self.status.setProperty("severity", "error")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.show()
