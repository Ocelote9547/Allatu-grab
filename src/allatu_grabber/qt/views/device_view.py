"""Vista de conexión con dispositivo / navegador (emulador rooteado, Chrome, etc.)."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..widgets import PrimaryButton, SecondaryButton


class DeviceView(QWidget):
    """Permite vincular la app con un navegador o emulador que ya tiene la sesión
    de Mediaset iniciada y, opcionalmente, el dispositivo Widevine (.wvd)."""

    go_watch = Signal()
    cookies_imported = Signal(str)
    wvd_selected = Signal(str)

    go_back = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("DeviceView")
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(40, 40, 40, 40)
        root.setSpacing(24)

        # ----- hero -----
        hero = QFrame()
        hero.setObjectName("DeviceHero")
        hero_lay = QVBoxLayout(hero)
        hero_lay.setSpacing(12)

        title = QLabel("Conectar dispositivo")
        title.setObjectName("DeviceTitle")

        subtitle = QLabel(
            "Vincula Allatu Grabber con el navegador o emulador donde ya tienes "
            "iniciada la sesión de Mediaset Infinity. Así la app puede usar tus "
            "cookies y, si lo tienes, el archivo .wvd de Widevine."
        )
        subtitle.setObjectName("DeviceSubtitle")
        subtitle.setWordWrap(True)

        hero_lay.addWidget(title)
        hero_lay.addWidget(subtitle)
        root.addWidget(hero)

        # ----- navegador -----
        br = QFrame()
        br.setObjectName("DeviceCard")
        br_lay = QVBoxLayout(br)
        br_lay.setContentsMargins(20, 18, 20, 18)
        br_lay.setSpacing(12)

        br_title = QLabel("Navegador con sesión iniciada")
        br_title.setObjectName("DeviceSection")
        br_lay.addWidget(br_title)

        br_hint = QLabel(
            "Copia las cookies del navegador (formato Netscape) y pégalas o selecciónalas. "
            "En Chrome/Edge/Firefox usa una extensión exportadora de cookies."
        )
        br_hint.setObjectName("DeviceHint")
        br_hint.setWordWrap(True)
        br_lay.addWidget(br_hint)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.browser_edit = QLineEdit()
        self.browser_edit.setPlaceholderText("Ruta a cookies.txt del navegador...")
        self.browser_edit.setReadOnly(True)
        btn_br = SecondaryButton("Seleccionar cookies")
        btn_br.setFixedWidth(140)
        btn_br.clicked.connect(self._pick_cookies)
        row.addWidget(self.browser_edit, 1)
        row.addWidget(btn_br)
        br_lay.addLayout(row)

        self.browser_chip = QLabel("Sin cookies vinculadas")
        self.browser_chip.setObjectName("DeviceChip")
        br_lay.addWidget(self.browser_chip)

        root.addWidget(br)

        # ----- emulador / .wvd -----
        ev = QFrame()
        ev.setObjectName("DeviceCard")
        ev_lay = QVBoxLayout(ev)
        ev_lay.setContentsMargins(20, 18, 20, 18)
        ev_lay.setSpacing(12)

        ev_title = QLabel("Emulador móvil (Widevine .wvd)")
        ev_title.setObjectName("DeviceSection")
        ev_lay.addWidget(ev_title)

        ev_hint = QLabel(
            "Si usas un emulador rooteado con Mediaset Infinity iniciado, indica la "
            "ruta al archivo .wvd de Widevine del dispositivo. Esto permite descifrar "
            "episodios protegidos."
        )
        ev_hint.setObjectName("DeviceHint")
        ev_hint.setWordWrap(True)
        ev_lay.addWidget(ev_hint)

        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self.wvd_edit = QLineEdit()
        self.wvd_edit.setPlaceholderText("Ruta al .wvd del emulador...")
        self.wvd_edit.setReadOnly(True)
        btn_wvd = SecondaryButton("Seleccionar .wvd")
        btn_wvd.setFixedWidth(140)
        btn_wvd.clicked.connect(self._pick_wvd)
        row2.addWidget(self.wvd_edit, 1)
        row2.addWidget(btn_wvd)
        ev_lay.addLayout(row2)

        self.wvd_chip = QLabel("Sin .wvd vinculado")
        self.wvd_chip.setObjectName("DeviceChip")
        ev_lay.addWidget(self.wvd_chip)

        root.addWidget(ev)

        # ----- acciones -----
        actions = QHBoxLayout()
        actions.setSpacing(12)

        btn_watch = PrimaryButton("Ir a vigilancia")
        btn_watch.setFixedHeight(48)
        btn_watch.clicked.connect(self.go_watch.emit)

        btn_back = SecondaryButton("Volver a bienvenida")
        btn_back.clicked.connect(self.go_back.emit)

        actions.addWidget(btn_back)
        actions.addWidget(btn_watch, 1)
        root.addLayout(actions)

        root.addStretch(1)

    # ------------------------------------------------------------------ slots
    def _pick_cookies(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        path, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar cookies.txt", str(self._home_dir()), "Text (*.txt)"
        )
        if path:
            self.browser_edit.setText(path)
            self.browser_chip.setText("Cookies vinculadas")
            self.browser_chip.setProperty("severity", "success")
            self.browser_chip.style().unpolish(self.browser_chip)
            self.browser_chip.style().polish(self.browser_chip)
            self.cookies_imported.emit(path)

    def _pick_wvd(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        path, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar .wvd", str(self._home_dir()), "Widevine (*.wvd)"
        )
        if path:
            self.wvd_edit.setText(path)
            self.wvd_chip.setText(".wvd vinculado")
            self.wvd_chip.setProperty("severity", "success")
            self.wvd_chip.style().unpolish(self.wvd_chip)
            self.wvd_chip.style().polish(self.wvd_chip)
            self.wvd_selected.emit(path)

    @staticmethod
    def _home_dir() -> str:
        from pathlib import Path

        return str(Path.home())



