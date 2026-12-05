"""Ventana principal: barra lateral, vistas, bandeja, workers y persistencia."""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from allatu_grabber.config import Settings
from allatu_grabber.exceptions import GrabError
from allatu_grabber.listing import Episode
from allatu_grabber.notify import cache_icon, send_toast, send_webhook
from allatu_grabber.ui.theme import ICONS_DIR, THEME_QSS
from allatu_grabber.ui.views.download_view import DownloadView
from allatu_grabber.ui.views.settings_view import SettingsView
from allatu_grabber.ui.views.watch_view import WatchView
from allatu_grabber.ui.widgets.log_drawer import LogDrawer
from allatu_grabber.ui.widgets.status_chip import StatusChip
from allatu_grabber.ui.widgets.toast import ToastManager
from allatu_grabber.ui.workers.grab_worker import GrabWorker
from allatu_grabber.ui.workers.watch_manager import WatchManager

APP_NAME = "Allatu Grabber"
ORG_NAME = "allatu-grabber"

_VIEW_DOWNLOAD = 0
_VIEW_WATCH = 1
_VIEW_SETTINGS = 2


def _icon(name: str) -> QtGui.QIcon:
    return QtGui.QIcon(str(ICONS_DIR / f"{name}.svg"))


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(980, 640)

        self._qsettings = QtCore.QSettings(ORG_NAME, APP_NAME)
        self._settings = Settings.load()
        self._worker: GrabWorker | None = None
        self._watch = WatchManager(self._settings)
        self._watch.match.connect(self._on_match)
        self._watch.session_expired.connect(self._on_session_expired)
        self._watch.error.connect(self._on_watch_error)

        self._build()
        self.setStyleSheet(THEME_QSS.read_text(encoding="utf-8") if THEME_QSS.is_file() else "")
        self._toast = ToastManager(self)
        self._setup_tray()
        self._restore()
        self._settings_view.load_from(self._settings)
        self._watch_view.set_poll_interval(self._settings.poll_interval_seconds)
        self._watch_view.set_active_hours(
            self._settings.active_hours_start, self._settings.active_hours_end
        )
        self._watch_view.set_auto_download(self._settings.auto_download)
        self._download_view.set_quality(self._settings.default_quality)

    # ------------------------------------------------------------------ UI
    def _build(self) -> None:
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        main = QtWidgets.QHBoxLayout(central)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)

        sidebar = QtWidgets.QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(76)
        col = QtWidgets.QVBoxLayout(sidebar)
        col.setContentsMargins(0, 16, 0, 16)
        col.setSpacing(12)
        self._navs: list[QtWidgets.QPushButton] = []
        for index, (name, label, tip) in enumerate(
            (
                ("download", "Descargar", "Descargar un episodio por URL"),
                ("watch", "Vigilar", "Vigilar el listado por coincidencias"),
                ("settings", "Ajustes", "Cookies, Widevine y comportamiento"),
            )
        ):
            button = QtWidgets.QPushButton(_icon(name), "")
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setToolTip(tip)
            button.clicked.connect(lambda _=False, i=index: self._switch(i))
            caption = QtWidgets.QLabel(label)
            caption.setObjectName("navLabel")
            wrapper = QtWidgets.QWidget()
            wrap = QtWidgets.QVBoxLayout(wrapper)
            wrap.setContentsMargins(0, 0, 0, 0)
            wrap.setSpacing(4)
            wrap.addWidget(button, alignment=QtCore.Qt.AlignHCenter)
            wrap.addWidget(caption, alignment=QtCore.Qt.AlignHCenter)
            col.addWidget(wrapper)
            self._navs.append(button)
        col.addStretch(1)
        main.addWidget(sidebar)

        content = QtWidgets.QWidget()
        content.setObjectName("contentPane")
        layout = QtWidgets.QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QtWidgets.QWidget()
        header.setObjectName("header")
        head = QtWidgets.QHBoxLayout(header)
        head.setContentsMargins(24, 0, 24, 0)
        self._title = QtWidgets.QLabel()
        self._title.setObjectName("viewTitle")
        self._subtitle = QtWidgets.QLabel()
        self._subtitle.setObjectName("viewSubtitle")
        head.addWidget(self._title)
        head.addWidget(self._subtitle)
        head.addStretch(1)
        self._chip = StatusChip("muted", "Listo")
        head.addWidget(self._chip)
        layout.addWidget(header)

        self._stack = QtWidgets.QStackedWidget()
        self._download_view = DownloadView()
        self._watch_view = WatchView()
        self._settings_view = SettingsView()
        for view in (self._download_view, self._watch_view, self._settings_view):
            self._stack.addWidget(view)
        layout.addWidget(self._stack, 1)

        self._log = LogDrawer()
        layout.addWidget(self._log)
        main.addWidget(content, 1)

        self._download_view.start_download.connect(self._start)
        self._download_view.cancel_download.connect(self._cancel)
        self._watch_view.armed_toggled.connect(self._arm)
        self._watch_view.poll_interval_changed.connect(self._poll_changed)
        self._watch_view.active_hours_changed.connect(self._hours_changed)
        self._watch_view.auto_download_changed.connect(self._auto_changed)
        self._watch_view.download_episode.connect(self._download_episode)
        self._watch_view.dismiss_episode.connect(
            lambda ep: self._log.append(f"Descartado: {ep.title}", "INFO")
        )
        self._settings_view.setting_changed.connect(self._setting_changed)
        self._settings_view.cookies_import_requested.connect(self._import_cookies)
        self._settings_view.wvd_browse_requested.connect(self._browse_wvd)
        self._settings_view.output_dir_browse_requested.connect(self._browse_output)
        self._settings_view.validate_cookies_requested.connect(self._validate_cookies)

    def _switch(self, index: int) -> None:
        self._stack.setCurrentIndex(index)
        for position, button in enumerate(self._navs):
            button.setChecked(position == index)
        titles = ("Descargar episodio", "Vigilar coincidencias", "Ajustes")
        subs = (
            "Pega la URL de un episodio y descárgalo.",
            "Vigila el listado por episodios de Marc en Lleida.",
            "Cookies, dispositivo Widevine y comportamiento.",
        )
        self._title.setText(titles[index])
        self._subtitle.setText(subs[index])
        self._qsettings.setValue("lastView", index)

    # ------------------------------------------------------------------ descarga
    def _start(self, params: dict) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        url = str(params.get("url") or "")
        if not url:
            return
        self._worker = GrabWorker(
            url,
            settings=self._settings,
            max_height=params.get("max_height"),
            license_url=params.get("license_url"),
            license_headers=params.get("license_headers") or {},
            default_kid=params.get("default_kid"),
            pssh=params.get("pssh"),
            key_override=params.get("key_override") or {},
        )
        self._worker.event.connect(self._on_event)
        self._worker.finished_result.connect(self._on_finished)
        self._worker.start()
        self._download_view.show_progress(True)
        self._download_view.set_phase("queued")
        self._chip.set_severity("muted")
        self._chip.set_text("Descargando…")
        self._log.append(f"Iniciando descarga: {url}", "INFO")

    def _cancel(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel()
            self._log.append("Cancelando descarga…", "INFO")

    def _on_event(self, event: dict) -> None:
        state = str(event.get("state", ""))
        if state == "progress":
            self._download_view.set_percent(event.get("percent"))
            self._download_view.set_speed_eta(str(event.get("speed", "—")), str(event.get("eta", "—")))
            return
        self._download_view.set_phase(state)
        if state != "queued":
            self._download_view.set_percent(None)
        message = event.get("message")
        if message:
            self._log.append(f"[{state}] {message}", "INFO")

    def _on_finished(self, result: object) -> None:
        self._worker = None
        self._download_view.show_progress(False)
        self._chip.set_severity("muted")
        self._chip.set_text("Listo")
        state = getattr(result, "state", "failed")
        if state == "done":
            out = getattr(result, "output_path", None)
            self._log.append(f"Completado: {out}", "INFO")
            self._toast.show("Descarga completada", f"Guardado en: {out}")
            self._webhook({"event": "download.done", "output": str(out)})
        elif state == "cancelled":
            self._toast.show("Descarga cancelada", "No se guardó ningún archivo.", dismiss_ms=3000)
        else:
            error = getattr(result, "error", None)
            if isinstance(error, GrabError):
                self._download_view.show_progress(True)
                self._download_view.show_error(error.user_message, error.fix)
                self._toast.show("Error de descarga", error.user_message, dismiss_ms=6000)
                self._log.append(f"[{error.code}] {error.user_message} | {error.fix}", "ERROR")
                self._webhook({"event": "download.failed", "code": error.code})

    def _webhook(self, payload: dict) -> None:
        if self._settings.webhook_url:
            threading.Thread(
                target=send_webhook, args=(self._settings.webhook_url, payload), daemon=True
            ).start()

    # ------------------------------------------------------------------ vigilancia
    def _arm(self, armed: bool) -> None:
        self._watch.arm() if armed else self._watch.disarm()

    def _reload_watch(self) -> None:
        was_armed = self._watch.is_armed()
        self._watch.disarm()
        self._watch = WatchManager(self._settings)
        self._watch.match.connect(self._on_match)
        self._watch.session_expired.connect(self._on_session_expired)
        self._watch.error.connect(self._on_watch_error)
        if was_armed:
            self._watch.arm()

    def _poll_changed(self, seconds: int) -> None:
        self._settings.poll_interval_seconds = seconds
        self._settings.save()
        self._reload_watch()

    def _hours_changed(self, start: int, end: int) -> None:
        self._settings.active_hours_start = start
        self._settings.active_hours_end = end
        self._settings.save()
        self._reload_watch()

    def _auto_changed(self, enabled: bool) -> None:
        self._settings.auto_download = enabled
        self._settings.save()
        self._reload_watch()

    def _on_match(self, episode: Episode) -> None:
        self._watch_view.add_match(episode)
        self._log.append(f"Coincidencia: {episode.title}", "INFO")
        self._toast.show("Nuevo episodio de Marc", episode.title)
        threading.Thread(
            target=self._system_toast, args=(episode,), daemon=True
        ).start()
        if self._settings.auto_download:
            self._start({"url": episode.canonical_url})

    def _system_toast(self, episode: Episode) -> None:
        send_toast(
            "Allatu Grabber — nuevo episodio",
            episode.title,
            icon=cache_icon(episode.thumbnail_url),
            launch_url=episode.canonical_url,
        )

    def _download_episode(self, episode: Episode) -> None:
        self._switch(_VIEW_DOWNLOAD)
        self._download_view.set_url(episode.canonical_url)

    def _on_session_expired(self, _event: dict) -> None:
        self._chip.set_severity("error")
        self._chip.set_text("Sesión expirada")
        self._toast.show("Sesión expirada", "Vuelve a importar las cookies.", dismiss_ms=6000)

    def _on_watch_error(self, event: dict) -> None:
        self._log.append(f"Error de vigilancia: {event.get('message', '')}", "ERROR")

    # ------------------------------------------------------------------ ajustes
    def _setting_changed(self, key: str, value: object) -> None:
        setattr(self._settings, key, value)
        try:
            self._settings.save()
        except Exception as exc:  # noqa: BLE001
            self._log.append(f"Ajuste no guardado ({key}): {exc}", "ERROR")

    def _import_cookies(self) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "cookies.txt", "", "Text (*.txt)")
        if not path:
            return
        self._settings.cookies_path = Path(path)
        self._settings.save()
        self._settings_view.set_paths(
            self._settings.cookies_path, self._settings.wvd_path, self._settings.output_dir
        )
        self._reload_watch()
        self._toast.show("Cookies importadas", path, dismiss_ms=4000)

    def _browse_wvd(self) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "device.wvd", "", "WVD (*.wvd)")
        if path:
            self._settings.wvd_path = Path(path)
            self._settings.save()
            self._settings_view.set_paths(
                self._settings.cookies_path, self._settings.wvd_path, self._settings.output_dir
            )

    def _browse_output(self) -> None:
        directory = QtWidgets.QFileDialog.getExistingDirectory(self, "Carpeta de salida")
        if directory:
            self._settings.output_dir = Path(directory)
            self._settings.save()
            self._download_view.set_output_dir(self._settings.output_dir)
            self._settings_view.set_paths(
                self._settings.cookies_path, self._settings.wvd_path, self._settings.output_dir
            )

    def _validate_cookies(self, path: str) -> None:
        def work() -> None:
            from allatu_grabber.listing import fetch_episodes
            from allatu_grabber.net import build_client

            target = Path(path) if path else self._settings.cookies_path
            try:
                episodes = fetch_episodes(self._settings.program_url, build_client(target))
                result = (True, f"Sesión válida ({len(episodes)} episodios)")
            except Exception as exc:  # noqa: BLE001
                result = (False, f"Sesión no válida: {exc}")
            QtCore.QMetaObject.invokeMethod(
                self,
                "_apply_validation",
                QtCore.Qt.QueuedConnection,
                QtCore.Q_ARG(bool, result[0]),
                QtCore.Q_ARG(str, result[1]),
            )

        threading.Thread(target=work, daemon=True).start()

    @QtCore.Slot(bool, str)
    def _apply_validation(self, ok: bool, message: str) -> None:
        self._settings_view.set_cookie_validation(ok, message)
        self._log.append(message, "INFO" if ok else "ERROR")

    # ------------------------------------------------------------------ persistencia
    def _restore(self) -> None:
        geometry = self._qsettings.value("geometry")
        if geometry:
            self.restoreGeometry(geometry)
        self._download_view.set_output_dir(self._settings.output_dir)
        self._switch(int(str(self._qsettings.value("lastView", 0) or 0)))

    def _save(self) -> None:
        self._qsettings.setValue("geometry", self.saveGeometry())

    # ------------------------------------------------------------------ bandeja
    def _setup_tray(self) -> None:
        self._tray = QtWidgets.QSystemTrayIcon(_icon("tray"), self)
        self._tray.setToolTip(APP_NAME)
        menu = QtWidgets.QMenu()
        menu.addAction("Abrir", self._show)
        self._pause_action = menu.addAction("Pausar vigilancia", self._toggle_watch)
        menu.addSeparator()
        menu.addAction("Salir", self._quit)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(
            lambda reason: self._show()
            if reason in (QtWidgets.QSystemTrayIcon.Trigger, QtWidgets.QSystemTrayIcon.DoubleClick)
            else None
        )
        self._tray.show()

    def _show(self) -> None:
        self.showNormal()
        self.activateWindow()

    def _toggle_watch(self) -> None:
        if self._watch.is_armed():
            self._watch.disarm()
            self._pause_action.setText("Reanudar vigilancia")
        else:
            self._watch.arm()
            self._pause_action.setText("Pausar vigilancia")

    def _quit(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel()
        self._watch.disarm()
        self._save()
        QtWidgets.QApplication.quit()

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:  # noqa: N802
        if self._worker is not None and self._worker.isRunning():
            event.ignore()
            self._toast.show("Descarga en curso", "Cancélala antes de cerrar.", dismiss_ms=4000)
            return
        self._save()
        self.hide()
        event.ignore()
