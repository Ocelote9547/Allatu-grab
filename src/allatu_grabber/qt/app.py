"""Application entry point for the Qt GUI."""

from __future__ import annotations

import os
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from .main_window import MainWindow
from .theme import load_stylesheet


def _enable_dpi_awareness() -> None:
    """High-DPI scaling (Windows-friendly, harmless on Linux)."""
    if hasattr(Qt, "AA_EnableHighDpiScaling"):
        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    if hasattr(Qt, "AA_UseHighDpiPixmaps"):
        QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    try:
        QApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
    except AttributeError:  # pragma: no cover - older Qt
        pass
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")


def _register_fonts() -> None:
    """Register bundled fonts if present; Segoe UI Variable is the design font."""
    fonts_dir = os.path.join(os.path.dirname(__file__), "..", "..", "resources", "fonts")
    if os.path.isdir(fonts_dir):
        for name in os.listdir(fonts_dir):
            if name.lower().endswith((".ttf", ".otf")):
                QFontDatabase.addApplicationFont(os.path.join(fonts_dir, name))


def main(argv=None) -> int:
    _enable_dpi_awareness()
    app = QApplication(argv or sys.argv)
    app.setApplicationName("Allatu Grabber")
    app.setOrganizationName("allatu")
    app.setQuitOnLastWindowClosed(False)

    _register_fonts()
    app.setStyleSheet(load_stylesheet())

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
