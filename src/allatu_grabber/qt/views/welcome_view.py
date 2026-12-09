"""Pantalla de bienvenida y primeros pasos para nuevos usuarios."""

from __future__ import annotations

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

from ..widgets import PrimaryButton, SecondaryButton


class WelcomeView(QWidget):
    """Pantalla inicial con checklist y acceso rápido a ajustes/vigilancia/tutorial."""

    go_settings = Signal()
    go_watch = Signal()
    go_tutorial = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("WelcomeView")
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(40, 40, 40, 40)
        root.setSpacing(22)

        # ----- hero -----
        hero = QFrame()
        hero.setObjectName("WelcomeHero")
        hero_lay = QVBoxLayout(hero)
        hero_lay.setSpacing(10)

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

        # ----- requisitos -----
        req_title = QLabel("Antes de empezar necesitas:")
        req_title.setObjectName("SectionTitle")
        root.addWidget(req_title)

        self.req_ffmpeg = QCheckBox(
            "ffmpeg y ffprobe instalados en el PATH del sistema."
        )
        self.req_cookies = QCheckBox(
            "cookies.txt de Mediaset Infinity exportado e importado en Ajustes."
        )
        self.req_wvd = QCheckBox(
            "Dispositivo .wvd autorizado (solo si vas a descargar episodios protegidos)."
        )
        self.req_wvd.setToolTip(
            "Opcional. Sin .wvd la vigilancia funciona, pero las descargas "
            "protegidas fallarán con 'clave inválida'."
        )

        for cb in (self.req_ffmpeg, self.req_cookies, self.req_wvd):
            cb.setObjectName("WelcomeCheck")
            root.addWidget(cb)

        root.addSpacing(10)

        # ----- acciones -----
        actions = QHBoxLayout()
        actions.setSpacing(12)

        btn_settings = PrimaryButton("Configurar ajustes")
        btn_settings.setFixedHeight(48)
        btn_settings.clicked.connect(self.go_settings.emit)

        btn_tutorial = SecondaryButton("Ver tutorial paso a paso")
        btn_tutorial.clicked.connect(self.go_tutorial.emit)

        btn_watch = SecondaryButton("Ir a vigilancia")
        btn_watch.clicked.connect(self.go_watch.emit)

        actions.addWidget(btn_settings, 1)
        actions.addWidget(btn_tutorial)
        actions.addWidget(btn_watch)
        root.addLayout(actions)

        root.addStretch(1)