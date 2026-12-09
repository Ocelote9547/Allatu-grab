"""Theme loading helpers."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QFile, QTextStream
from PySide6.QtGui import QIcon

# theme.py lives in src/allatu_grabber/qt; resources lives at project root.
# Using parents[2] incorrectly looked for src/resources, silently disabling
# the whole visual theme when running from the source checkout.
RESOURCES_DIR = Path(__file__).resolve().parents[3] / "resources"
ICONS_DIR = RESOURCES_DIR / "icons"
THEME_PATH = RESOURCES_DIR / "theme.qss"


def load_stylesheet() -> str:
    """Return the QSS theme as a string."""
    qss = QFile(str(THEME_PATH))
    if not qss.open(QFile.ReadOnly | QFile.Text):  # pragma: no cover - defensive
        return ""
    stream = QTextStream(qss)
    return stream.readAll()


def icon(name: str) -> QIcon:
    """Load an icon SVG from resources/icons/<name>.svg."""
    path = ICONS_DIR / f"{name}.svg"
    return QIcon(str(path)) if path.exists() else QIcon()
