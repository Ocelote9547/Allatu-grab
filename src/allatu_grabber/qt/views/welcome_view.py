"""Pantalla de bienvenida y primeros pasos para nuevos usuarios."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..widgets import Chip, PrimaryButton, SecondaryButton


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
        root.setSpacing(24)

        # ----- hero -----
        hero = QFrame()
        hero.setObjectName("WelcomeHero")
        hero_lay = QVBoxLayout(hero)
        hero_lay.setSpacing(12)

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

        self.card_ffmpeg = self._status_card("ffmpeg / ffprobe", "No detectado", "warning")
        self.card_cookies = self._status_card("Cookies de Mediaset", "No vinculadas", "warning")
        self.card_wvd = self._status_card("Dispositivo .wvd", "No configurado", "warning")

        cards = QHBoxLayout()
        cards.setSpacing(12)
        cards.addWidget(self.card_ffmpeg, 1)
        cards.addWidget(self.card_cookies, 1)
        cards.addWidget(self.card_wvd, 1)
        root.addLayout(cards)

        root.addSpacing(10)

        # ----- acciones rápidas -----
        act_title = QLabel("Primeros pasos")
        act_title.setObjectName("SectionTitle")
        root.addWidget(act_title)

        actions = QVBoxLayout()
        actions.setSpacing(10)

        btn_device = PrimaryButton("Conectar navegador o emulador")
        btn_device.setFixedHeight(52)
        btn_device.clicked.connect(self.go_device.emit)

        btn_settings = SecondaryButton("Configurar ajustes manualmente")
        btn_settings.setFixedHeight(44)
        btn_settings.clicked.connect(self.go_settings.emit)

        btn_tutorial = SecondaryButton("Ver tutorial paso a paso")
        btn_tutorial.setFixedHeight(44)
        btn_tutorial.clicked.connect(self.go_tutorial.emit)

        btn_watch = SecondaryButton("Ir a vigilancia")
        btn_watch.setFixedHeight(44)
        btn_watch.clicked.connect(self.go_watch.emit)

        for btn in (btn_device, btn_settings, btn_tutorial, btn_watch):
            actions.addWidget(btn)

        root.addLayout(actions)
        root.addStretch(1)

    # ------------------------------------------------------------------ helpers
    def _status_card(self, name: str, text: str, severity: str) -> QFrame:
        card = QFrame()
        card.setObjectName("WelcomeCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(8)

        name_lbl = QLabel(name)
        name_lbl.setObjectName("WelcomeCardName")
        value_lbl = QLabel(text)
        value_lbl.setObjectName("WelcomeCardValue")
        chip = Chip(text, severity)
        chip.setObjectName("WelcomeCardChip")

        lay.addWidget(name_lbl)
        lay.addWidget(value_lbl)
        lay.addWidget(chip)
        return card

    # ------------------------------------------------------------------ public API
    def refresh_status(self, binaries_ok: bool, cookies_ok: bool, wvd_ok: bool) -> None:
        self._set_card(self.card_ffmpeg, binaries_ok)
        self._set_card(self.card_cookies, cookies_ok)
        self._set_card(self.card_wvd, wvd_ok)

    @staticmethod
    def _set_card(card: QFrame, ok: bool) -> None:
        chip = card.findChild(QLabel, "WelcomeCardChip")
        value = card.findChild(QLabel, "WelcomeCardValue")
        if ok:
            chip.setText("OK")
            chip.setProperty("severity", "success")
            value.setText("Configurado")
        else:
            chip.setText("Falta")
            chip.setProperty("severity", "warning")
            value.setText("No configurado")
        chip.style().unpolish(chip)
        chip.style().polish(chip)
        value.style().unpolish(value)
        value.style().polish(value)
