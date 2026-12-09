"""Settings view: cookies, .wvd, output template, retention, webhook, tray."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..widgets import Chip, PrimaryButton, SecondaryButton


class SettingsView(QWidget):
    """Settings view.

    Emits:
        save_settings(dict)
        import_cookies_requested()
        choose_wvd_requested()
        choose_output_requested()
    """

    save_settings = Signal(dict)
    import_cookies_requested = Signal()
    choose_wvd_requested = Signal()
    choose_output_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._build_ui()

    # ------------------------------------------------------------------ build
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        content_lay = QVBoxLayout(content)
        content_lay.setContentsMargins(0, 0, 4, 0)
        content_lay.setSpacing(18)
        scroll.setWidget(content)
        root.addWidget(scroll)

        def section(title: str) -> QVBoxLayout:
            lab = QLabel(title)
            lab.setObjectName("SectionLabel")
            content_lay.addWidget(lab)
            frame = QFrame()
            frame.setObjectName("Card")
            lay = QVBoxLayout(frame)
            lay.setContentsMargins(18, 16, 18, 16)
            lay.setSpacing(12)
            content_lay.addWidget(frame)
            return lay

        # ----- cookies -----
        c_lay = section("Cookies de sesión")
        row = QHBoxLayout()
        row.setSpacing(10)
        self.cookies_edit = QLineEdit()
        self.cookies_edit.setPlaceholderText("Ruta a cookies.txt (Netscape)...")
        self.cookies_edit.setReadOnly(True)
        import_btn = SecondaryButton("Importar cookies")
        import_btn.setFixedWidth(140)
        import_btn.clicked.connect(self.import_cookies_requested.emit)
        row.addWidget(self.cookies_edit, 1)
        row.addWidget(import_btn)
        c_lay.addLayout(row)
        self.cookies_chip = Chip("Sin cookies", "muted")
        c_lay.addWidget(self.cookies_chip)

        # ----- .wvd -----
        w_lay = section("Dispositivo Widevine (.wvd)")
        row = QHBoxLayout()
        row.setSpacing(10)
        self.wvd_edit = QLineEdit()
        self.wvd_edit.setPlaceholderText("Ruta al archivo .wvd...")
        self.wvd_edit.setReadOnly(True)
        wvd_btn = SecondaryButton("Examinar .wvd")
        wvd_btn.setFixedWidth(130)
        wvd_btn.clicked.connect(self.choose_wvd_requested.emit)
        row.addWidget(self.wvd_edit, 1)
        row.addWidget(wvd_btn)
        w_lay.addLayout(row)
        wvd_hint = QLabel(
            "Opcional. Solo necesario para descifrar episodios protegidos con Widevine."
        )
        wvd_hint.setObjectName("Muted")
        wvd_hint.setWordWrap(True)
        w_lay.addWidget(wvd_hint)

        # ----- output template -----
        t_lay = section("Plantilla de nombre de archivo")
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(QLabel("Template:"))
        self.template_edit = QLineEdit()
        self.template_edit.setPlaceholderText("AllaTu_{date}_{slug}")
        row.addWidget(self.template_edit, 1)
        t_lay.addLayout(row)
        t_hint = QLabel("Campos disponibles: {date} {slug}")
        t_hint.setObjectName("Muted")
        t_lay.addWidget(t_hint)

        # ----- output dir -----
        o_lay = section("Carpeta de salida")
        row = QHBoxLayout()
        row.setSpacing(10)
        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText("Carpeta de episodios...")
        self.output_edit.setReadOnly(True)
        out_btn = SecondaryButton("Elegir carpeta")
        out_btn.setFixedWidth(130)
        out_btn.clicked.connect(self.choose_output_requested.emit)
        row.addWidget(self.output_edit, 1)
        row.addWidget(out_btn)
        o_lay.addLayout(row)

        # ----- retention -----
        r_lay = section("Retención")
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(QLabel("Días de retención (0 = sin borrar):"))
        self.retention_spin = QSpinBox()
        self.retention_spin.setRange(0, 365)
        self.retention_spin.setValue(30)
        self.retention_spin.setFixedWidth(90)
        row.addWidget(self.retention_spin)
        row.addStretch(1)
        r_lay.addLayout(row)

        # ----- webhook -----
        w2_lay = section("Webhook (opcional)")
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(QLabel("URL:"))
        self.webhook_edit = QLineEdit()
        self.webhook_edit.setPlaceholderText("https://tudominio/webhook")
        row.addWidget(self.webhook_edit, 1)
        w2_lay.addLayout(row)

        # ----- tray -----
        self.tray_cb = QCheckBox("Iniciar minimizado a la bandeja del sistema")
        self.tray_cb.setChecked(False)
        content_lay.addWidget(self.tray_cb)

        # ----- save -----
        self.save_btn = PrimaryButton("Guardar ajustes")
        self.save_btn.setFixedHeight(52)
        self.save_btn.clicked.connect(self._emit_save)
        content_lay.addWidget(self.save_btn)
        content_lay.addStretch(1)

    # ------------------------------------------------------------------ slots
    def _emit_save(self) -> None:
        self.save_settings.emit({
            "cookies_path": self.cookies_edit.text().strip() or None,
            "wvd_path": self.wvd_edit.text().strip() or None,
            "output_dir": self.output_edit.text().strip() or None,
            "output_template": self.template_edit.text().strip() or "AllaTu_{date}_{slug}",
            "retention_days": self.retention_spin.value(),
            "webhook_url": self.webhook_edit.text().strip() or None,
            "start_minimized": self.tray_cb.isChecked(),
        })

    # ------------------------------------------------------------------ public API
    def load_settings(self, settings) -> None:
        self.cookies_edit.setText(str(settings.cookies_path or ""))
        self.wvd_edit.setText(str(settings.wvd_path or ""))
        self.output_edit.setText(str(settings.output_dir or ""))
        self.template_edit.setText(
            getattr(settings, "output_template", "") or "AllaTu_{date}_{slug}"
        )
        self.retention_spin.setValue(getattr(settings, "retention_days", 30))
        self.webhook_edit.setText(getattr(settings, "webhook_url", "") or "")
        self.tray_cb.setChecked(getattr(settings, "start_minimized", False))
        self._refresh_cookies_chip(bool(settings.cookies_path))

    def _refresh_cookies_chip(self, present: bool) -> None:
        self.cookies_chip.setText(
            "Cookies configuradas" if present else "Sin cookies"
        )
        self.cookies_chip.setProperty("severity", "success" if present else "muted")
        self.cookies_chip.style().unpolish(self.cookies_chip)
        self.cookies_chip.style().polish(self.cookies_chip)
        self.cookies_chip.show()

    def set_cookies_state(self, path: str | None, valid: bool) -> None:
        if path:
            self.cookies_edit.setText(path)
            self.cookies_chip.setText("Cookies válidas" if valid else "Cookies inválidas")
            self.cookies_chip.setProperty("severity", "success" if valid else "error")
        else:
            self.cookies_chip.setText("Sin cookies")
            self.cookies_chip.setProperty("severity", "muted")
        self.cookies_chip.style().unpolish(self.cookies_chip)
        self.cookies_chip.style().polish(self.cookies_chip)
        self.cookies_chip.show()
