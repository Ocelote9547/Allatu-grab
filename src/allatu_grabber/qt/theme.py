"""Theme loading helpers (works in dev and inside PyInstaller onefile .exe)."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QFile, QTextStream
from PySide6.QtGui import QIcon

# En desarrollo: src/allatu_grabber/qt -> padres hasta la raíz del proyecto.
# En PyInstaller onefile: sys._MEIPASS es la carpeta temporal con los recursos.
if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    _BASE = Path(sys._MEIPASS)
else:
    _BASE = Path(__file__).resolve().parents[3]

RESOURCES_DIR = _BASE / "resources"
ICONS_DIR = RESOURCES_DIR / "icons"
THEME_PATH = RESOURCES_DIR / "theme.qss"


def _resolve_resource(path: Path) -> Path:
    """Devuelve la ruta real del recurso, intentando _MEIPASS primero."""
    if path.exists():
        return path
    alt = Path(sys._MEIPASS) / path.name if getattr(sys, "frozen", False) else None
    if alt and alt.exists():
        return alt
    return path


def load_stylesheet() -> str:
    """Return the QSS theme as a string."""
    theme = _resolve_resource(THEME_PATH)
    qss = QFile(str(theme))
    if not qss.open(QFile.ReadOnly | QFile.Text):  # pragma: no cover - defensive
        return ""
    stream = QTextStream(qss)
    return stream.readAll()


def icon(name: str) -> QIcon:
    """Load an icon SVG from resources/icons/<name>.svg."""
    path = _resolve_resource(ICONS_DIR / f"{name}.svg")
    return QIcon(str(path)) if path.exists() else QIcon()
