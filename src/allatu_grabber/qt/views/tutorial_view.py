"""Asistente visual para preparar allatu-grabber."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..widgets import PrimaryButton, SecondaryButton


class TutorialPage(QWidget):
    """Página de configuración con instrucciones y referencia técnica."""

    def __init__(
        self,
        title: str,
        body: str,
        command: str | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("TutorialPage")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 30, 32, 30)
        lay.setSpacing(20)

        title_row = QHBoxLayout()
        title_row.setSpacing(14)
        step_text, _, title_text = title.partition("—")
        step = QLabel(step_text.strip())
        step.setObjectName("TutorialStep")
        step.setAlignment(Qt.AlignCenter)
        title_lbl = QLabel(title_text.strip() or title)
        title_lbl.setObjectName("TutorialTitle")
        title_row.addWidget(step)
        title_row.addWidget(title_lbl, 1)
        lay.addLayout(title_row)

        body_lbl = QLabel(body)
        body_lbl.setObjectName("TutorialBody")
        body_lbl.setWordWrap(True)
        lay.addWidget(body_lbl)

        if command:
            cmd_frame = QFrame()
            cmd_frame.setObjectName("CommandCard")
            cmd_lay = QVBoxLayout(cmd_frame)
            cmd_lay.setContentsMargins(18, 16, 18, 16)
            cmd_lay.setSpacing(10)
            cmd_label = QLabel("Referencia")
            cmd_label.setObjectName("CommandLabel")
            cmd_text = QLabel(command)
            cmd_text.setObjectName("CommandText")
            cmd_text.setWordWrap(True)
            cmd_text.setTextInteractionFlags(
                Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard
            )
            cmd_lay.addWidget(cmd_label)
            cmd_lay.addWidget(cmd_text)
            lay.addWidget(cmd_frame)

        lay.addStretch(1)


class TutorialView(QWidget):
    """Asistente multipágina para preparar la aplicación."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(18)

        hero = QFrame()
        hero.setObjectName("TutorialHero")
        hero_lay = QVBoxLayout(hero)
        hero_lay.setContentsMargins(24, 20, 24, 20)
        hero_lay.setSpacing(8)
        hero_title = QLabel("Pon Allatu a punto")
        hero_title.setObjectName("TutorialHeroTitle")
        hero_subtitle = QLabel(
            "Prepara la sesión, revisa los requisitos y deja lista la vigilancia "
            "de Marc de Lleida."
        )
        hero_subtitle.setObjectName("TutorialHeroSubtitle")
        hero_subtitle.setWordWrap(True)
        hero_lay.addWidget(hero_title)
        hero_lay.addWidget(hero_subtitle)
        root.addWidget(hero)

        self.steps_bar = QHBoxLayout()
        self.steps_bar.setSpacing(8)
        self.step_labels: list[QLabel] = []
        for index, text in enumerate(
            ("Requisitos", "Sesión", "Widevine", "Herramientas", "Listo")
        ):
            label = QLabel(f"{index + 1}  {text}")
            label.setObjectName("TutorialStepItem")
            label.setAlignment(Qt.AlignCenter)
            self.step_labels.append(label)
            self.steps_bar.addWidget(label, 1)
        root.addLayout(self.steps_bar)

        self.stack = QStackedWidget()
        self.stack.setObjectName("TutorialStack")
        self.pages = [
            TutorialPage(
                "1/5 — Qué necesitas",
                "Para vigilar el listado necesitas una conexión a internet y la "
                "aplicación instalada. Para descargar episodios, además, hacen "
                "falta una sesión válida, un dispositivo Widevine autorizado y "
                "las herramientas multimedia.",
            ),
            TutorialPage(
                "2/5 — Sesión de Mediaset Infinity",
                "La aplicación usa tus cookies de sesión para consultar contenido "
                "al que ya tienes acceso. En Chrome, Edge o Firefox puedes usar "
                "una extensión de la tienda oficial que exporte cookies en formato "
                "Netscape, por ejemplo “Get cookies.txt LOCALLY” o una equivalente "
                "con buenas reseñas. Entra primero en mediasetinfinity.es, inicia "
                "sesión, abre la extensión solo en ese dominio y guarda cookies.txt. "
                "No compartas nunca ese archivo: equivale a tu sesión.",
                command=(
                    "Ajustes  >  Cookies de sesión  >  Importar cookies\n"
                    "Selecciona el cookies.txt exportado en formato Netscape."
                ),
            ),
            TutorialPage(
                "3/5 — Dispositivo Widevine",
                "El archivo .wvd no se descarga desde una extensión del navegador "
                "ni se obtiene desde una página pública. Representa un dispositivo "
                "Widevine y debe proceder de una fuente autorizada que te permita "
                "usarlo. Si Mediaset o el proveedor no te lo proporciona, deja "
                "este campo vacío: la vigilancia del listado puede seguir "
                "funcionando, pero una descarga protegida no podrá completarse. "
                "No intentes extraerlo de un navegador, móvil o dispositivo ajeno.",
                command=(
                    "Ajustes  >  Dispositivo Widevine (.wvd)\n"
                    "Selecciona únicamente un archivo autorizado."
                ),
            ),
            TutorialPage(
                "4/5 — Herramientas del sistema",
                "La descarga y comprobación de vídeo necesitan ffmpeg, ffprobe "
                "y mp4decrypt disponibles en PATH. Comprueba el estado desde "
                "preflight antes de intentar una descarga.",
                command=(
                    "winget install FFmpeg.FFmpeg\n"
                    "winget install Bento4.Bento4"
                ),
            ),
            TutorialPage(
                "5/5 — Lista para vigilar",
                "Abre Vigilancia, confirma el objetivo Marc + Lleida y activa "
                "la vigilancia. La aplicación comprobará el listado según el "
                "intervalo configurado y mostrará aquí las coincidencias.",
                command="Vigilancia  >  Activar vigilancia",
            ),
        ]
        for page in self.pages:
            self.stack.addWidget(page)
        root.addWidget(self.stack, 1)

        nav = QHBoxLayout()
        nav.setSpacing(12)
        self.btn_prev = SecondaryButton("Anterior")
        self.btn_prev.setFixedWidth(120)
        self.btn_prev.clicked.connect(self._prev)
        self.page_indicator = QLabel("Página 1 de 5")
        self.page_indicator.setObjectName("Muted")
        self.page_indicator.setAlignment(Qt.AlignCenter)
        self.btn_next = PrimaryButton("Siguiente")
        self.btn_next.setFixedWidth(120)
        self.btn_next.clicked.connect(self._next)
        nav.addWidget(self.btn_prev)
        nav.addWidget(self.page_indicator, 1)
        nav.addWidget(self.btn_next)
        root.addLayout(nav)
        self._update_indicator()

    def _prev(self) -> None:
        index = self.stack.currentIndex()
        if index > 0:
            self.stack.setCurrentIndex(index - 1)
        self._update_indicator()

    def _next(self) -> None:
        index = self.stack.currentIndex()
        if index < self.stack.count() - 1:
            self.stack.setCurrentIndex(index + 1)
        self._update_indicator()

    def _update_indicator(self) -> None:
        index = self.stack.currentIndex()
        total = self.stack.count()
        self.page_indicator.setText(f"Página {index + 1} de {total}")
        self.btn_prev.setEnabled(index > 0)
        self.btn_next.setEnabled(index < total - 1)
        self.btn_next.setText("Terminar" if index == total - 1 else "Siguiente")
        for step, label in enumerate(self.step_labels):
            label.setProperty("active", step == index)
            label.setProperty("complete", step < index)
            label.style().unpolish(label)
            label.style().polish(label)
