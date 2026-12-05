"""Main application window: sidebar, stacked views, tray, workers, persistence."""

from __future__ import annotations

from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from allatu_grabber.config import Settings
from allatu_grabber.exceptions import GrabError
from allatu_grabber.listing import Episode
from allatu_grabber.net import build_client
from allatu_grabber.notify import send_toast, send_webhook
from allatu_grabber.ui.theme import (
    ICONS_DIR,
    THEME_QSS,
)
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

_SETTINGS_KEYS = ("geometry", "windowState", "lastView", "outputDir")


def _icon(name: str) -> QtGui.QIcon:
    return QtGui.QIcon(str(ICONS_DIR / f"{name}.svg"))


class MainWindow(QtWidgets.QMainWindow):
    """Single-window app: Download / Watch / Settings, tray-enabled."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(980, 640)

        # Persistence
        self._settings = QtCore.QSettings(ORG_NAME, APP_NAME)
        core_settings = Settings.load()
        self._output_dir = Path(core_settings.output_dir)

        # Core clients / managers
        self._client = build_client(core_settings.cookies_path)
        self._watch_manager = WatchManager(core_settings)
        self._grab_worker: GrabWorker | None = None
        self._quit_requested = False

        # UI
        self._build_ui()
        self._apply_theme()
        self._restore_settings_controls()
        self._restore_geometry()

        # Wire watch manager → UI
        self._connect_watch_manager(self._watch_manager)

        # Tray
        self._setup_tray()
        if self._settings.value("startMinimizedToTray", False, type=bool):
            self.hide()

        # Toasts (bottom-right, auto-dismiss).
        self._toast = ToastManager(self)

        # Log handler bridge (structlog → drawer) is wired by the app.

    # ------------------------------------------------------------------ build
    def _build_ui(self) -> None:
        central = QtWidgets.QWidget()
        central.setObjectName("root")
        self.setCentralWidget(central)

        main_layout = QtWidgets.QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ---- Sidebar
        self._sidebar = QtWidgets.QWidget()
        self._sidebar.setObjectName("sidebar")
        self._sidebar.setFixedWidth(76)
        sidebar_layout = QtWidgets.QVBoxLayout(self._sidebar)
        sidebar_layout.setContentsMargins(0, 16, 0, 16)
        sidebar_layout.setSpacing(12)

        self._nav_download = QtWidgets.QPushButton(_icon("download"), "")
        self._nav_download.setObjectName("navButton")
        self._nav_download.setCheckable(True)
        self._nav_download.setChecked(True)
        self._nav_download.clicked.connect(lambda: self._switch_view(0))
        self._lbl_download = QtWidgets.QLabel("Descargar")
        self._lbl_download.setObjectName("navLabel")

        self._nav_watch = QtWidgets.QPushButton(_icon("watch"), "")
        self._nav_watch.setObjectName("navButton")
        self._nav_watch.setCheckable(True)
        self._nav_watch.clicked.connect(lambda: self._switch_view(1))
        self._lbl_watch = QtWidgets.QLabel("Vigilar")
        self._lbl_watch.setObjectName("navLabel")

        self._nav_settings = QtWidgets.QPushButton(_icon("settings"), "")
        self._nav_settings.setObjectName("navButton")
        self._nav_settings.setCheckable(True)
        self._nav_settings.clicked.connect(lambda: self._switch_view(2))
        self._lbl_settings = QtWidgets.QLabel("Ajustes")
        self._lbl_settings.setObjectName("navLabel")

        for btn, label in (
            (self._nav_download, self._lbl_download),
            (self._nav_watch, self._lbl_watch),
            (self._nav_settings, self._lbl_settings),
        ):
            col = QtWidgets.QVBoxLayout()
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(4)
            col.addWidget(btn, alignment=QtCore.Qt.AlignHCenter)
            col.addWidget(label, alignment=QtCore.Qt.AlignHCenter)
            wrapper = QtWidgets.QWidget()
            wrapper.setLayout(col)
            sidebar_layout.addWidget(wrapper)

        sidebar_layout.addStretch(1)
        main_layout.addWidget(self._sidebar)

        # ---- Content pane
        content = QtWidgets.QWidget()
        content.setObjectName("contentPane")
        content_layout = QtWidgets.QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        # Header
        self._header = QtWidgets.QWidget()
        self._header.setObjectName("header")
        header_layout = QtWidgets.QHBoxLayout(self._header)
        header_layout.setContentsMargins(24, 0, 24, 0)
        self._view_title = QtWidgets.QLabel("Descargar episodio")
        self._view_title.setObjectName("viewTitle")
        self._view_subtitle = QtWidgets.QLabel("Pega la URL de un episodio de ¡Allá tu! y descárgalo.")
        self._view_subtitle.setObjectName("viewSubtitle")
        header_layout.addWidget(self._view_title)
        header_layout.addWidget(self._view_subtitle)
        header_layout.addStretch(1)
        # status chip in header
        self._header_chip = StatusChip("muted", "Listo")
        header_layout.addWidget(self._header_chip)
        content_layout.addWidget(self._header)

        # Stacked views
        self._stack = QtWidgets.QStackedWidget()
        self._download_view = DownloadView()
        self._watch_view = WatchView()
        self._settings_view = SettingsView()
        self._stack.addWidget(self._download_view)
        self._stack.addWidget(self._watch_view)
        self._stack.addWidget(self._settings_view)
        content_layout.addWidget(self._stack, 1)

        # ---- Wire view signals
        self._download_view.start_download.connect(self._on_start_download)
        self._download_view.cancel_download.connect(self._on_cancel_download)
        self._download_view.output_dir_changed.connect(self._on_download_output_dir_changed)
        self._download_view.set_output_dir(self._output_dir)

        self._watch_view.armed_toggled.connect(self._on_watch_armed_toggled)
        self._watch_view.poll_interval_changed.connect(self._on_poll_interval_changed)
        self._watch_view.active_hours_changed.connect(self._on_active_hours_changed)
        self._watch_view.notify_only_changed.connect(self._on_notify_only_changed)
        self._watch_view.auto_download_changed.connect(self._on_auto_download_changed)
        self._watch_view.poll_once_requested.connect(self._watch_manager.poll_once)
        self._watch_view.download_episode.connect(self._on_watch_download_episode)
        self._watch_view.dismiss_episode.connect(self._on_watch_dismiss_episode)

        self._settings_view.setting_changed.connect(self._on_setting_changed)
        self._settings_view.cookies_import_requested.connect(self._on_import_cookies)
        self._settings_view.wvd_browse_requested.connect(self._on_browse_wvd)
        self._settings_view.output_dir_browse_requested.connect(self._on_browse_output_dir)
        self._settings_view.validate_cookies_requested.connect(self._on_validate_cookies)

        content_layout.addStretch(0)
        main_layout.addWidget(content, 1)

        # ---- Log drawer
        self._log_drawer = LogDrawer()
        content_layout.addWidget(self._log_drawer)

    def _apply_theme(self) -> None:
        if THEME_QSS.is_file():
            self.setStyleSheet(THEME_QSS.read_text(encoding="utf-8"))

    # ------------------------------------------------------------------ view switching
    def _switch_view(self, index: int) -> None:
        self._stack.setCurrentIndex(index)
        self._nav_download.setChecked(index == _VIEW_DOWNLOAD)
        self._nav_watch.setChecked(index == _VIEW_WATCH)
        self._nav_settings.setChecked(index == _VIEW_SETTINGS)
        titles = ("Descargar episodio", "Vigilar coincidencias", "Ajustes")
        subs = (
            "Pega la URL de un episodio de ¡Allá tu! y descárgalo.",
            "Vigila el listado del programa por episodios de Marc (Lleida / Lérida).",
            "Configura cookies, dispositivo Widevine y comportamiento.",
        )
        self._view_title.setText(titles[index])
        self._view_subtitle.setText(subs[index])
        self._settings.setValue("lastView", index)

    # ------------------------------------------------------------------ download flow
    def _on_start_download(self, params: dict[str, object]) -> None:
        if self._grab_worker is not None and self._grab_worker.isRunning():
            return
        url = params.get("url", "")
        if not url:
            return

        settings = Settings.load()
        self._grab_worker = GrabWorker(
            url,
            settings=settings,
            license_url=params.get("license_url"),
            default_kid=params.get("default_kid"),
            key_override=params.get("key_override") or {},
        )
        self._grab_worker.started.connect(self._on_grab_started)
        self._grab_worker.event.connect(self._on_grab_event)
        self._grab_worker.finished.connect(self._on_grab_finished)
        self._grab_worker.start()

        self._download_view.show_progress(True)
        self._download_view.set_phase("queued")
        self._download_view.set_progress(0)
        self._download_view.set_busy(False)
        self._header_chip.set_severity("muted")
        self._header_chip.set_text("Descargando…")
        self._log_drawer.append(f"Iniciando descarga: {url}", "INFO")

    def _on_cancel_download(self) -> None:
        if self._grab_worker is not None and self._grab_worker.isRunning():
            self._grab_worker.cancel()
            self._log_drawer.append("Cancelando descarga…", "INFO")

    def _on_grab_started(self) -> None:
        pass

    def _on_grab_event(self, event: dict[str, object]) -> None:
        state = event.get("state", "")
        self._download_view.set_phase(state)
        if state in ("downloading", "keys", "decrypting", "remuxing", "verifying", "resolving"):
            self._download_view.set_busy(True)
        if "output_path" in event and state == "done":
            self._download_view.set_progress(100)
            self._download_view.set_busy(False)
            self._download_view.set_done()
        self._log_drawer.append(f"[{state}] {event.get('message', '')}", "INFO")

    def _on_grab_finished(self, result) -> None:
        self._grab_worker = None
        self._download_view.show_progress(False)
        self._header_chip.set_severity("muted")
        self._header_chip.set_text("Listo")

        if result.state == "done":
            out = result.output_path
            self._log_drawer.append(f"Descarga completada: {out}", "INFO")
            self._toast.show("Descarga completada", f"Guardado en: {out}")
            self._maybe_webhook({"event": "download.done", "output": str(out) if out else None})
        elif result.state == "cancelled":
            self._log_drawer.append("Descarga cancelada por el usuario.", "WARNING")
            self._toast.show("Descarga cancelada", "No se guardó ningún archivo.", dismiss_ms=3000)
            self._ensure_no_partial_file()
        else:
            exc = result.error
            if isinstance(exc, GrabError):
                self._log_drawer.append(f"Error [{exc.code}]: {exc.user_message} | {exc.fix}", "ERROR")
                self._download_view.show_error(exc.user_message, exc.fix)
                self._toast.show("Error de descarga", exc.user_message, dismiss_ms=6000)
                self._maybe_webhook({"event": "download.failed", "code": exc.code, "message": exc.user_message})
            else:
                msg = str(exc)
                self._log_drawer.append(f"Error inesperado: {msg}", "ERROR")
                self._toast.show("Error inesperado", msg, dismiss_ms=6000)
        # Ensure UI returns to idle
        if result.state == "done":
            self._download_view.set_done()
        if self._quit_requested:
            self._save_geometry()
            QtWidgets.QApplication.quit()

    def _ensure_no_partial_file(self) -> None:
        """The core cleans its temp dir; ensure nothing lingers in output."""
        # Core moves atomically only after verification, so a cancelled job
        # leaves no file in the output folder. Nothing extra to do here.

    def _maybe_webhook(self, payload: dict[str, object]) -> None:
        url = self.webhook_url()
        if url:
            try:
                send_webhook(url, payload)
            except Exception:  # noqa: BLE001
                pass

    # ------------------------------------------------------------------ watch flow
    def _on_watch_armed_toggled(self, checked: bool) -> None:
        if checked:
            self._watch_manager.arm()
        else:
            self._watch_manager.disarm()

    def _watch_armed_changed(self, armed: bool) -> None:
        self._watch_view.set_armed(armed)

    def _on_poll_interval_changed(self, seconds: int) -> None:
        settings = Settings.load()
        settings.poll_interval_seconds = seconds
        settings.save()
        # Recreate watcher to pick up new interval
        self._recreate_watch_manager()

    def _on_active_hours_changed(self, start: int, end: int) -> None:
        settings = Settings.load()
        settings.active_hours_start = start
        settings.active_hours_end = end
        settings.save()
        self._recreate_watch_manager()

    def _on_notify_only_changed(self, enabled: bool) -> None:
        # notify_only is not a core field; keep in QSettings only
        self._settings.setValue("notifyOnly", enabled)

    def _on_auto_download_changed(self, enabled: bool) -> None:
        settings = Settings.load()
        settings.auto_download = enabled
        settings.save()
        self._recreate_watch_manager()

    def _connect_watch_manager(self, manager: WatchManager) -> None:
        manager.match.connect(self._on_watch_match)
        manager.session_expired.connect(self._on_session_expired)
        manager.error.connect(self._on_watch_error)
        manager.started.connect(lambda: self._watch_armed_changed(True))
        manager.stopped.connect(lambda: self._watch_armed_changed(False))

    def _recreate_watch_manager(self) -> None:
        old_manager = self._watch_manager
        was_armed = old_manager.is_armed()
        old_manager.disarm()
        self._watch_manager = WatchManager(Settings.load())
        self._connect_watch_manager(self._watch_manager)
        old_manager.deleteLater()
        if was_armed:
            self._watch_manager.arm()

    def _on_watch_match(self, episode: Episode) -> None:
        self._watch_view.add_match(episode)
        self._log_drawer.append(f"Coincidencia: {episode.title} ({episode.date})", "INFO")
        if self._settings.value("notifyOnly", True, type=bool):
            self._toast.show(
                "Nueva coincidencia",
                episode.title,
                dismiss_ms=5000,
            )
            try:
                send_toast(
                    "Allatu Grabber — nueva coincidencia",
                    episode.title,
                    icon=episode.thumbnail_url,
                    launch_url=episode.canonical_url,
                )
            except Exception:  # noqa: BLE001
                pass
        # La descarga automática pertenece al Watcher del núcleo. La UI no
        # debe iniciar una segunda operación ni simular una descarga manual.

    def _on_watch_download_episode(self, episode: Episode) -> None:
        # Switch to download view and prefill URL
        self._switch_view(0)
        self._download_view._url_field.setText(episode.canonical_url)
        self._download_view.set_output_dir(self._output_dir)

    def _on_watch_dismiss_episode(self, episode: Episode) -> None:
        self._log_drawer.append(f"Descartado: {episode.title}", "INFO")

    def _on_session_expired(self, event: dict[str, object]) -> None:
        self._log_drawer.append("Sesión expirada. Importa cookies nuevamente.", "ERROR")
        self._toast.show("Sesión expirada", "Vuelve a importar las cookies.", dismiss_ms=6000)
        self._header_chip.set_severity("error")
        self._header_chip.set_text("Sesión expirada")

    def _on_watch_error(self, event: dict[str, object]) -> None:
        self._log_drawer.append(f"Error de vigilancia: {event.get('message', '')}", "ERROR")

    # ------------------------------------------------------------------ settings flow
    def _on_setting_changed(self, key: str, value) -> None:
        settings = Settings.load()
        if key == "output_template":
            self._settings.setValue("outputTemplate", value)
        elif key == "retention_days":
            settings.retention_days = int(value)
            settings.save()
        elif key == "webhook_url":
            self._settings.setValue("webhookUrl", value)
        elif key == "start_minimized_to_tray":
            self._settings.setValue("startMinimizedToTray", bool(value))

    def _on_import_cookies(self) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Seleccionar cookies.txt", "", "Text (*.txt)")
        if not path:
            return
        settings = Settings.load()
        settings.cookies_path = Path(path)
        settings.save()
        self._settings_view.set_cookies_path(settings.cookies_path)
        self._client = build_client(settings.cookies_path)
        self._recreate_watch_manager()
        self._toast.show("Cookies importadas", f"Cookies importadas desde {path}", dismiss_ms=4000)

    def _on_browse_wvd(self) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Seleccionar device.wvd", "", "WVD (*.wvd)")
        if path:
            settings = Settings.load()
            settings.wvd_path = Path(path)
            settings.save()
            self._settings_view.set_wvd_path(settings.wvd_path)

    def _on_download_output_dir_changed(self, path: object) -> None:
        if not isinstance(path, Path):
            return
        self._output_dir = path
        settings = Settings.load()
        settings.output_dir = path
        settings.save()

    def _on_browse_output_dir(self) -> None:
        directory = QtWidgets.QFileDialog.getExistingDirectory(self, "Seleccionar carpeta de salida")
        if directory:
            self._output_dir = Path(directory)
            self._download_view.set_output_dir(self._output_dir)
            settings = Settings.load()
            settings.output_dir = self._output_dir
            settings.save()

    def _on_validate_cookies(self, path_str: str) -> None:
        # Light validation: attempt to fetch the program listing.
        from allatu_grabber.listing import fetch_episodes

        path = Path(path_str) if path_str else Settings.load().cookies_path
        client = build_client(path)
        try:
            episodes = fetch_episodes(Settings.load().program_url, client)
            ok = True
            message = f"Sesión válida ({len(episodes)} episodios listados)"
        except Exception as exc:  # noqa: BLE001
            ok = False
            message = f"Sesión no válida: {exc}"
        self._settings_view.set_cookie_validation(ok, message)
        self._log_drawer.append(message, "INFO" if ok else "ERROR")

    def webhook_url(self) -> str:
        return str(self._settings.value("webhookUrl", ""))

    def _restore_settings_controls(self) -> None:
        settings = Settings.load()
        self._settings_view.set_cookies_path(settings.cookies_path)
        self._settings_view.set_wvd_path(settings.wvd_path)
        self._settings_view.set_retention(settings.retention_days)
        self._settings_view.set_output_template(
            str(self._settings.value("outputTemplate", "AllaTu_{date}_{slug}"))
        )
        self._settings_view.set_webhook_url(self.webhook_url())
        self._settings_view.set_start_minimized_to_tray(
            self._settings.value("startMinimizedToTray", False, type=bool)
        )
        self._watch_view.set_poll_interval(settings.poll_interval_seconds)
        self._watch_view.set_active_hours(settings.active_hours_start, settings.active_hours_end)
        self._watch_view.set_auto_download(settings.auto_download)
        self._watch_view.set_notify_only(
            self._settings.value("notifyOnly", True, type=bool)
        )
        self._download_view.set_output_dir(self._output_dir)

    # ------------------------------------------------------------------ persistence
    def _restore_geometry(self) -> None:
        geometry = self._settings.value("geometry")
        if geometry:
            self.restoreGeometry(geometry)
        state = self._settings.value("windowState")
        if isinstance(state, QtCore.QByteArray):
            self.restoreState(state)
        try:
            last_view = int(self._settings.value("lastView", 0))
        except (TypeError, ValueError):
            last_view = _VIEW_DOWNLOAD
        if last_view not in (_VIEW_DOWNLOAD, _VIEW_WATCH, _VIEW_SETTINGS):
            last_view = _VIEW_DOWNLOAD
        self._switch_view(last_view)

    def _save_geometry(self) -> None:
        self._settings.setValue("geometry", self.saveGeometry())
        self._settings.setValue("windowState", self.saveState())

    # ------------------------------------------------------------------ tray
    def _setup_tray(self) -> None:
        self._tray = QtWidgets.QSystemTrayIcon(_icon("tray"), self)
        self._tray.setToolTip(APP_NAME)
        menu = QtWidgets.QMenu()
        menu.addAction("Abrir", self._show_normal)
        act_pause = menu.addAction("Pausar vigilancia", self._toggle_watcher_from_tray)
        self._act_pause = act_pause
        menu.addSeparator()
        menu.addAction("Salir", self._quit_app)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.show()

    def _show_normal(self) -> None:
        self.showNormal()
        self.activateWindow()

    def _toggle_watcher_from_tray(self) -> None:
        armed = self._watch_manager.is_armed()
        if armed:
            self._watch_manager.disarm()
            self._act_pause.setText("Reanudar vigilancia")
        else:
            self._watch_manager.arm()
            self._act_pause.setText("Pausar vigilancia")

    def _on_tray_activated(self, reason: QtWidgets.QSystemTrayIcon.ActivationReason) -> None:
        if reason in (QtWidgets.QSystemTrayIcon.Trigger, QtWidgets.QSystemTrayIcon.DoubleClick):
            self._show_normal()

    def _quit_app(self) -> None:
        self._quit_requested = True
        self._watch_manager.disarm()
        if self._grab_worker is not None and self._grab_worker.isRunning():
            self._grab_worker.cancel()
            self._log_drawer.append("Cerrando tras cancelar la tarea en curso…", "INFO")
            return
        self._save_geometry()
        QtWidgets.QApplication.quit()

    # ------------------------------------------------------------------ window events
    def closeEvent(self, event: QtGui.QCloseEvent) -> None:  # noqa: D401
        if self._grab_worker is not None and self._grab_worker.isRunning():
            event.ignore()
            self._toast.show("Descarga en curso", "Finaliza o cancela la descarga antes de cerrar.", dismiss_ms=4000)
            return
        self._save_geometry()
        self._watch_manager.disarm()
        self.hide()
        self._tray.show()
        event.ignore()
