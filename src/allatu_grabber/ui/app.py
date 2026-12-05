"""Application entry point: QApplication, theme, logging bridge, main window."""

from __future__ import annotations

import logging
import sys

from PySide6 import QtCore, QtWidgets

from allatu_grabber.logging_setup import setup as setup_logging
from allatu_grabber.ui.main_window import MainWindow
from allatu_grabber.ui.theme import THEME_QSS

_APP: QtWidgets.QApplication | None = None


class QtLogHandler(logging.Handler):
    """Forwards stdlib log records to the main window's log drawer."""

    def __init__(self, on_record) -> None:
        super().__init__()
        self._on_record = on_record

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            level = record.levelname
            # Marshal to GUI thread
            QtCore.QMetaObject.invokeMethod(
                self, "_emit_record", QtCore.Qt.QueuedConnection,
                QtCore.Q_ARG(str, msg), QtCore.Q_ARG(str, level),
            )
        except Exception:  # noqa: BLE001
            pass

    @QtCore.Slot(str, str)
    def _emit_record(self, msg: str, level: str) -> None:
        self._on_record(msg, level)


def main() -> int:
    global _APP
    _APP = QtWidgets.QApplication(sys.argv)
    _APP.setApplicationName("Allatu Grabber")
    _APP.setOrganizationName("allatu-grabber")
    _APP.setQuitOnLastWindowClosed(False)

    setup_logging(level="INFO")

    # Dark theme
    if THEME_QSS.is_file():
        _APP.setStyleSheet(THEME_QSS.read_text(encoding="utf-8"))

    window = MainWindow()

    # Bridge stdlib logging → log drawer
    handler = QtLogHandler(window._log_drawer.append)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logging.getLogger().addHandler(handler)

    start_minimized = window._settings.value("startMinimizedToTray", False)
    if str(start_minimized).lower() == "true":
        window._tray.show()
        window.hide()
    else:
        window.show()

    return _APP.exec()


if __name__ == "__main__":
    raise SystemExit(main())
