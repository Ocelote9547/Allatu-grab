"""Punto de entrada: QApplication, tema, puente de logging y ventana."""

from __future__ import annotations

import logging
import sys

from PySide6 import QtCore, QtWidgets

from allatu_grabber.config import Settings
from allatu_grabber.logging_setup import setup as setup_logging
from allatu_grabber.ui.main_window import MainWindow


class QtLogHandler(logging.Handler):
    def __init__(self, sink) -> None:
        super().__init__()
        self._sink = sink

    def emit(self, record: logging.LogRecord) -> None:
        try:
            message = self.format(record)
        except Exception:  # noqa: BLE001
            return
        QtCore.QMetaObject.invokeMethod(
            self,
            "_push",
            QtCore.Qt.QueuedConnection,
            QtCore.Q_ARG(str, message),
            QtCore.Q_ARG(str, record.levelname),
        )

    @QtCore.Slot(str, str)
    def _push(self, message: str, level: str) -> None:
        self._sink(message, level)


def main() -> int:
    app = QtWidgets.QApplication(sys.argv)
    app.setApplicationName("Allatu Grabber")
    app.setOrganizationName("allatu-grabber")
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")

    setup_logging()
    window = MainWindow()

    handler = QtLogHandler(window._log.append)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logging.getLogger().addHandler(handler)

    if Settings.load().start_minimized_to_tray:
        window._tray.show()
    else:
        window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
