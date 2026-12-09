"""Pantalla de bienvenida y primeros pasos para nuevos usuarios."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..theme import icon
from ..widgets import PrimaryButton, SecondaryButton


class StatusCard(QWidget):
    """Tarjeta de estado grande: icono, nombre y valor con chip de severidad."""

    def __init__(
        self,
        icon_name: str,
        name: str,
        value: str,
        severity: str = "warning",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("WelcomeCard")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(16)

        self.icon_lbl = QLabel()
        self.icon_lbl.setPixmap(icon(icon_name).pixmap(32, 32))
        self.icon_lbl.setScaledContents(True)
        self.icon_lbl.setFixedSize(32, 32)

        info = QVBoxLayout()
        info.setSpacing(4)
        name_lbl = QLabel(name)
        name_lbl.setObjectName("WelcomeCardName")
        self.value_lbl = QLabel(value)
        self.value_lbl.setObjectName("WelcomeCardValue")
        info.addWidget(name_lbl)
        info.addWidget(self.value_lbl)

        self.chip = QLabel(value.upper() if len(value) < 12 else value)
        self.chip.setObjectName("WelcomeCardChip")
        self.chip.setProperty("severity", severity)
        self.chip.setAlignment(Qt.AlignCenter)

        lay.addWidget(self.icon_lbl)
        lay.addLayout(info, 1)
        lay.addWidget(self.chip)

    def set_ok(self) -> None:
        self.value_lbl.setText("Configurado")
        self.chip.setText("OK")
        self.chip.setProperty("severity", "success")
        self.chip.style().unpolish(self.chip)
        self.chip.style().polish(self.chip)

    def set_missing(self) -> None:
        self.value_lbl.setText("No configurado")
        self.chip.setText("FALTA")
        self.chip.setProperty("severity", "warning")
        self.chip.style().unpolish(self.chip)
        self.chip.style().polish(self.chip)


class WelcomeView(QWidget):
    """Pantalla inicial con estado del entorno y acceso rápido."""

    go_settings = Signal()
    go_watch = Signal()
    go_tutorial = Signal()
    go_device = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("WelcomeView")
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(40, 40, 40, 40)
        root.setSpacing(26)

        # ----- hero -----
        hero = QFrame()
        hero.setObjectName("WelcomeHero")
        hero_lay = QVBoxLayout(hero)
        hero_lay.setSpacing(14)

        title = QLabel("Allatu Grabber")
        title.setObjectName("WelcomeTitle")

        subtitle = QLabel(
            "Vigila el listado de ¡Allá tú! y descarga episodios "
            "protegidos con Widevine de Mediaset Infinity."
        )
        subtitle.setObjectName("WelcomeSubtitle")
        subtitle.setWordWrap(True)

        goal = QLabel("Objetivo de vigilancia: Marc de Lleida")
        goal.setObjectName("WelcomeGoal")

        hero_lay.addWidget(title)
        hero_lay.addWidget(subtitle)
        hero_lay.addWidget(goal)
        root.addWidget(hero)

        # ----- estado del entorno -----
        st_title = QLabel("Estado del entorno")
        st_title.setObjectName("SectionTitle")
        root.addWidget(st_title)

        self.card_ffmpeg = StatusCard("download", "ffmpeg / ffprobe", "No configurado", "warning")
        self.card_cookies = StatusCard("link", "Cookies de Mediaset", "No vinculadas", "warning")
        self.card_wvd = StatusCard("folder", "Dispositivo .wvd", "No configurado", "warning")

        cards = QHBoxLayout()
        cards.setSpacing(14)
        cards.addWidget(self.card_ffmpeg, 1)
        cards.addWidget(self.card_cookies, 1)
        cards.addWidget(self.card_wvd, 1)
        root.addLayout(cards)

        root.addSpacing(12)

        # ----- acciones rápidas -----
        act_title = QLabel("Primeros pasos")
        act_title.setObjectName("SectionTitle")
        root.addWidget(act_title)

        actions = QVBoxLayout()
        actions.setSpacing(12)

        btn_device = PrimaryButton("Conectar navegador o emulador")
        btn_device.setFixedHeight(56)
        btn_device.clicked.connect(self.go_device.emit)

        btn_settings = SecondaryButton("Configurar ajustes manualmente")
        btn_settings.setFixedHeight(48)
        btn_settings.clicked.connect(self.go_settings.emit)

        btn_tutorial = SecondaryButton("Ver tutorial paso a paso")
        btn_tutorial.setFixedHeight(48)
        btn_tutorial.clicked.connect(self.go_tutorial.emit)

        btn_watch = SecondaryButton("Ir a vigilancia")
        btn_watch.setFixedHeight(48)
        btn_watch.clicked.connect(self.go_watch.emit)

        for btn in (btn_device, btn_settings, btn_tutorial, btn_watch):
            actions.addWidget(btn)

        root.addLayout(actions)
        root.addStretch(1)

    # ------------------------------------------------------------------ public API
    def refresh_status(
        self, binaries_ok: bool, cookies_ok: bool, wvd_ok: bool
    ) -> None:
        if binaries_ok:
            self.card_ffmpeg.set_ok()
        else:
            self.card_ffmpeg.set_missing()
        if cookies_ok:
            self.card_cookies.set_ok()
        else:
            self.card_cookies.set_missing()
        if wvd_ok:
            self.card_wvd.set_ok()
        else:
            self.card_wvd.set_missing()
