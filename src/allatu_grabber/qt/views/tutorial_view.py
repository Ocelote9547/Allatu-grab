"""Vista de tutorial con páginas para conseguir los archivos necesarios."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..widgets import PrimaryButton, SecondaryButton


class TutorialPage(QWidget):
    """Una página del tutorial: título, texto y opcionalmente un comando."""

    def __init__(
        self,
        title: str,
        body: str,
        command: str | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(14)

        title_lbl = QLabel(title)
        title_lbl.setObjectName("ViewTitle")

        body_lbl = QLabel(body)
        body_lbl.setObjectName("ViewSubtitle")
        body_lbl.setWordWrap(True)

        lay.addWidget(title_lbl)
        lay.addWidget(body_lbl)

        if command:
            cmd_frame = QWidget()
            cmd_frame.setObjectName("Surface")
            cmd_lay = QVBoxLayout(cmd_frame)
            cmd_lay.setContentsMargins(14, 12, 14, 12)
            cmd_label = QLabel("Comando:")
            cmd_label.setObjectName("Muted")
            cmd_text = QLabel(command)
            cmd_text.setObjectName("Value")
            cmd_text.setWordWrap(True)
            cmd_text.setTextInteractionFlags(
                Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard
            )
            cmd_lay.addWidget(cmd_label)
            cmd_lay.addWidget(cmd_text)
            lay.addWidget(cmd_frame)

        lay.addStretch(1)


class TutorialView(QWidget):
    """Tutorial multipágina para configurar la app antes del primer grab."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._build_ui()

    # ------------------------------------------------------------------ build
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        self.title_lbl = QLabel("Tutorial — primeros pasos")
        self.title_lbl.setObjectName("ViewTitle")
        header.addWidget(self.title_lbl, 1)
        root.addLayout(header)

        self.stack = QStackedWidget()

        self.pages = [
            TutorialPage(
                "1/5 — Qué necesitas",
                "Antes de descargar tu primer episodio necesitas cuatro cosas: "
                "las cookies de sesión de Mediaset Infinity, un dispositivo "
                "Widevine (.wvd), los binarios ffmpeg/ffprobe/mp4decrypt y la "
                "URL del episodio. Este tutorial te guía paso a paso.",
            ),
            TutorialPage(
                "2/5 — Cookies de sesión (cookies.txt)",
                "La app necesita autenticarse en mediasetinfinity.es. "
                "Instala una extensión exportadora de cookies (formato Netscape) "
                "en tu navegador, entra a mediasetinfinity.es, inicia sesión y "
                "exporta las cookies a un archivo cookies.txt.",
                command="allatu cookies C:\\ruta\\a\\cookies.txt",
            ),
            TutorialPage(
                "3/5 — Dispositivo Widevine (.wvd)",
                "Los episodios con DRM necesitan un dispositivo .wvd para "
                "descifrar el contenido. Coloca el archivo .wvd en cualquier "
                "ruta y configúralo en Ajustes > Dispositivo Widevine (.wvd). "
                "Sin .wvd los episodios DRM fallan con 'clave inválida'.",
                command="(config.json)  wvd_path: C:\\ruta\\a\\dispositivo.wvd",
            ),
            TutorialPage(
                "4/5 — Binarios externos (ffmpeg / ffprobe / mp4decrypt)",
                "La app necesita ffmpeg, ffprobe y mp4decrypt en el PATH. "
                "En Windows instálalos con winget:",
                command=(
                    "winget install FFmpeg.FFmpeg\n"
                    "winget install Bento4.Bento4"
                ),
            ),
            TutorialPage(
                "5/5 — Primera ejecución",
                "1. Ejecuta: allatu preflight --selftest  (debe salir con código 0).\n"
                "2. Descarga un episodio:\n"
                "   allatu grab \"https://www.mediasetinfinity.es/.../player/\"\n"
                "3. O activa la vigilancia: allatu watch --once",
            ),
        ]

        for page in self.pages:
            self.stack.addWidget(page)

        root.addWidget(self.stack, 1)

        # ---- navegación ----
        nav = QHBoxLayout()
        nav.setSpacing(8)

        self.btn_prev = SecondaryButton("Anterior")
        self.btn_prev.setFixedWidth(110)
        self.btn_prev.clicked.connect(self._prev)
        self.btn_prev.setEnabled(False)

        self.page_indicator = QLabel("Página 1 de 5")
        self.page_indicator.setObjectName("Muted")
        self.page_indicator.setAlignment(Qt.AlignCenter)

        self.btn_next = PrimaryButton("Siguiente")
        self.btn_next.setFixedWidth(110)
        self.btn_next.clicked.connect(self._next)

        nav.addWidget(self.btn_prev)
        nav.addWidget(self.page_indicator, 1)
        nav.addWidget(self.btn_next)

        root.addLayout(nav)

        self._update_indicator()

    # ------------------------------------------------------------------ nav
    def _prev(self) -> None:
        idx = self.stack.currentIndex()
        if idx > 0:
            self.stack.setCurrentIndex(idx - 1)
        self._update_indicator()

    def _next(self) -> None:
        idx = self.stack.currentIndex()
        if idx < self.stack.count() - 1:
            self.stack.setCurrentIndex(idx + 1)
        self._update_indicator()

    def _update_indicator(self) -> None:
        idx = self.stack.currentIndex()
        total = self.stack.count()
        self.page_indicator.setText(f"Página {idx + 1} de {total}")
        self.btn_prev.setEnabled(idx > 0)
        self.btn_next.setEnabled(idx < total - 1)
        self.btn_next.setText("Finalizar" if idx == total - 1 else "Siguiente")
