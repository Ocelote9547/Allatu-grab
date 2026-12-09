"""Main window: shell, navigation, workers, tray, toasts, log drawer."""

from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import QSettings, QSize, Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import QGraphicsDropShadowEffect
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from ..notify import Notifier
from ..state import State
from .theme import icon
from .views.device_view import DeviceView
from .views.download_view import DownloadView
from .views.settings_view import SettingsView
from .views.tutorial_view import TutorialView
from .views.welcome_view import WelcomeView
from .views.watch_view import WatchView
from .watch_worker import WatchWorker
from .widgets import Chip, StatusBar, ToastManager
from .worker import GrabWorker

ORG = "allatu"
APP = "allatu-grabber"


class LogDrawer(QWidget):
    """Collapsible severity-colored log drawer at the bottom of the window."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("LogDrawer")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self.toggle_btn = QPushButton("Registro  ▾")
        self.toggle_btn.setFixedHeight(32)
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.setChecked(False)
        self.toggle_btn.clicked.connect(self._toggle)
        lay.addWidget(self.toggle_btn)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setMaximumHeight(0)

        self.list = QListWidget()
        self.list.setFrameShape(QListWidget.NoFrame)
        self.list.setStyleSheet(
            "QListWidget { background:#0B0D11; border:none; padding:6px; }"
            "QListWidget::item { border:none; padding:4px 8px; }"
        )
        self.scroll.setWidget(self.list)
        lay.addWidget(self.scroll)

    def _toggle(self) -> None:
        open_ = self.toggle_btn.isChecked()
        self.toggle_btn.setText("Registro  ▴" if open_ else "Registro  ▾")
        self.scroll.setMaximumHeight(200 if open_ else 0)

    def add(self, message: str, sev: str = "info") -> None:
        item = QListWidgetItem(message)
        color = QColor({
            "success": "#22C55E",
            "warning": "#F59E0B",
            "error": "#EF4444",
        }.get(sev, "#8B939E"))
        item.setForeground(color)
        self.list.addItem(item)
        self.list.scrollToBottom()


def _apply_shadow(widget: QWidget, blur: int = 16, offset_y: int = 4) -> None:
    """Aplica una sombra suave a un widget (tarjeta, etc.)."""
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setXOffset(0)
    effect.setYOffset(offset_y)
    effect.setColor(QColor(0, 0, 0, 60))
    widget.setGraphicsEffect(effect)


class MainWindow(QWidget):
    """Single-window shell: sidebar + stacked views + tray + toasts."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Allatu Grabber — ¡Allá tú!")
        self.setMinimumSize(1120, 720)
        self.setObjectName("Root")

        # ---- core -------------------------------------------------------
        from allatu_grabber.config import AppSettings

        self.settings = AppSettings()
        self.state = State(self.settings.state_path())
        self.notifier = Notifier(
            app_id="Allatu Grabber",
            webhook_url=getattr(self.settings, "webhook_url", None) or None,
        )
        self.toast_mgr = ToastManager(self)

        self.grab_worker: GrabWorker | None = None
        self.watch_worker: WatchWorker | None = None

        # ---- UI ---------------------------------------------------------
        self._build_ui()
        self._restore_state()

        # ---- apply settings to views -----------------------------------
        self.watch_view.load_settings(self.settings)
        self.settings_view.load_settings(self.settings)
        self._apply_ui_settings_to_view()
        self._refresh_header_status()
        self.welcome_view.refresh_status(
            self._binaries_ok(),
            bool(self.settings.cookies_path and self.settings.cookies_path.exists()),
            bool(self.settings.wvd_path and self.settings.wvd_path.exists()),
        )
        self._setup_tray()

        # Primera ejecución: si no hay cookies, mostrar bienvenida.
        if not self.settings.cookies_path or not self.settings.cookies_path.exists():
            self._switch(4)

    def _binaries_ok(self) -> bool:
        return all(
            shutil.which(b) is not None for b in ("ffmpeg", "ffprobe", "mp4decrypt")
        )

    # ------------------------------------------------------------------ build
    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ----- sidebar -----
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        s_lay = QVBoxLayout(sidebar)
        s_lay.setContentsMargins(16, 24, 16, 20)
        s_lay.setSpacing(6)

        brand = QLabel("ALLATU")
        brand.setObjectName("Brand")
        s_lay.addWidget(brand)
        brand_sub = QLabel("Grabber")
        brand_sub.setObjectName("BrandSubtitle")
        s_lay.addWidget(brand_sub)
        s_lay.addSpacing(24)

        self.btn_download = self._nav_button("download", "Descargas", 0)
        self.btn_watch = self._nav_button("watch", "Vigilancia", 1)
        self.btn_settings = self._nav_button("settings", "Ajustes", 2)
        self.btn_tutorial = self._nav_button("info", "Tutorial", 3)
        self.btn_device = self._nav_button("link", "Dispositivo", 5)
        self.btn_welcome = self._nav_button("info", "Bienvenida", 4)
        self.btn_download.setChecked(True)

        for btn in (
            self.btn_download,
            self.btn_watch,
            self.btn_settings,
            self.btn_tutorial,
            self.btn_device,
            self.btn_welcome,
        ):
            s_lay.addWidget(btn)
        s_lay.addStretch(1)

        sidebar_hint = QLabel("Uso personal\nMediaset Infinity")
        sidebar_hint.setObjectName("SidebarHint")
        sidebar_hint.setWordWrap(True)
        s_lay.addWidget(sidebar_hint)
        root.addWidget(sidebar)

        # ----- content -----
        content = QWidget()
        content.setObjectName("Content")
        c_lay = QVBoxLayout(content)
        c_lay.setContentsMargins(0, 0, 0, 0)
        c_lay.setSpacing(0)

        # header
        header = QWidget()
        header.setObjectName("Header")
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(20, 0, 20, 0)
        self.view_title = QLabel("Descargas")
        self.view_title.setObjectName("ViewTitle")
        self.view_sub = QLabel("")
        self.view_sub.setObjectName("ViewSubtitle")
        vcol = QVBoxLayout()
        vcol.setContentsMargins(0, 0, 0, 0)
        vcol.setSpacing(2)
        vcol.addWidget(self.view_title)
        vcol.addWidget(self.view_sub)
        h_lay.addLayout(vcol, 1)
        self.header_chip = Chip("Preparado", "muted")
        h_lay.addWidget(self.header_chip, 0)
        c_lay.addWidget(header)

        # stacked views
        self.stack = QStackedWidget()

        self.download_view = DownloadView()
        self.watch_view = WatchView()
        self.settings_view = SettingsView()
        self.tutorial_view = TutorialView()
        self.welcome_view = WelcomeView()
        self.device_view = DeviceView()

        self.stack.addWidget(self.download_view)
        self.stack.addWidget(self.watch_view)
        self.stack.addWidget(self.settings_view)
        self.stack.addWidget(self.tutorial_view)
        self.stack.addWidget(self.welcome_view)
        self.stack.addWidget(self.device_view)

        c_lay.addWidget(self.stack, 1)

        # status bar
        self.status = StatusBar()
        c_lay.addWidget(self.status)

        # log drawer
        self.log = LogDrawer()
        c_lay.addWidget(self.log)

        root.addWidget(content, 1)

        # ----- signals -----
        self.btn_download.clicked.connect(lambda: self._switch(0))
        self.btn_watch.clicked.connect(lambda: self._switch(1))
        self.btn_settings.clicked.connect(lambda: self._switch(2))
        self.btn_tutorial.clicked.connect(lambda: self._switch(3))
        self.btn_device.clicked.connect(lambda: self._switch(5))
        self.btn_welcome.clicked.connect(lambda: self._switch(4))

        # download
        self.download_view.start_download.connect(self._start_download)
        self.download_view.cancel_download.connect(self._cancel_download)

        # watch
        self.watch_view.toggle_watcher.connect(self._toggle_watcher)
        self.watch_view.config_changed.connect(self._watch_config_changed)
        self.watch_view.download_match.connect(self._download_match)
        self.watch_view.dismiss_match.connect(self._dismiss_match)

        # settings
        self.settings_view.save_settings.connect(self._save_settings)
        self.settings_view.import_cookies_requested.connect(self._import_cookies)
        self.settings_view.choose_wvd_requested.connect(self._choose_wvd)
        self.settings_view.choose_output_requested.connect(self._choose_output)

        # welcome
        self.welcome_view.go_settings.connect(lambda: self._switch(2))
        self.welcome_view.go_watch.connect(lambda: self._switch(1))
        self.welcome_view.go_tutorial.connect(lambda: self._switch(3))
        self.welcome_view.go_device.connect(lambda: self._switch(5))

        # device
        self.device_view.go_back.connect(lambda: self._switch(4))
        self.device_view.go_watch.connect(lambda: self._switch(1))
        self.device_view.cookies_imported.connect(self._on_device_cookies)
        self.device_view.wvd_selected.connect(self._on_device_wvd)

    def _nav_button(self, icon_name: str, label: str, index: int):
        btn = QPushButton()
        btn.setFixedHeight(50)
        btn.setText(f"  {label}")
        btn.setIcon(icon(icon_name))
        btn.setIconSize(QSize(18, 18))
        btn.setToolTip(label)
        btn.setCheckable(True)
        btn.setAutoExclusive(True)
        btn.setProperty("viewIndex", index)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setObjectName("NavButton")
        return btn

    # ------------------------------------------------------------------ nav
    def _switch(self, index: int) -> None:
        for btn in (
            self.btn_download,
            self.btn_watch,
            self.btn_settings,
            self.btn_tutorial,
            self.btn_device,
            self.btn_welcome,
        ):
            btn.setChecked(btn.property("viewIndex") == index)
        self.stack.setCurrentIndex(index)
        titles = [
            "Descargas",
            "Vigilancia",
            "Ajustes",
            "Tutorial",
            "Bienvenida",
            "Conectar dispositivo",
        ]
        subs = [
            "Descarga un episodio de ¡Allá tú! por su URL.",
            "Vigila el listado buscando a Marc de Lleida.",
            "Configura cookies, .wvd y rutas de salida.",
            "Cómo conseguir cookies.txt, .wvd y los binarios necesarios.",
            "Pantalla de bienvenida y primeros pasos.",
            "Vincula tu navegador o emulador con sesión iniciada.",
        ]
        self.view_title.setText(titles[index])
        self.view_sub.setText(subs[index])
        self._save_state()

    def _refresh_header_status(self) -> None:
        """Show a truthful readiness state instead of a static 'ready' label."""
        missing: list[str] = []
        for binary in ("ffmpeg", "ffprobe", "mp4decrypt"):
            if shutil.which(binary) is None:
                missing.append(binary)
        if not self.settings.cookies_path or not self.settings.cookies_path.exists():
            missing.append("cookies")
        if not self.settings.wvd_path or not self.settings.wvd_path.exists():
            missing.append(".wvd")
        if missing:
            self.header_chip.setText("Revisión pendiente")
            self.header_chip.setProperty("severity", "warning")
            self.header_chip.setToolTip("Falta configurar: " + ", ".join(missing))
        else:
            self.header_chip.setText("Listo para usar")
            self.header_chip.setProperty("severity", "success")
            self.header_chip.setToolTip("Entorno y credenciales configurados")
        self.header_chip.style().unpolish(self.header_chip)
        self.header_chip.style().polish(self.header_chip)

    # ------------------------------------------------------------------ download flow
    def _start_download(self, url: str, output_dir: str, options: dict) -> None:
        if self.grab_worker and self.grab_worker.isRunning():
            self.status.show_status(
                "warning", "Ya hay una descarga en curso.",
                "Espera a que termine o cáncelala."
            )
            return
        self.log.add(f"Iniciando descarga: {url}", "info")
        self.download_view.start_job()
        self.grab_worker = GrabWorker(
            url,
            output_dir,
            settings=self.settings,
            cookies_path=self.settings.cookies_path,
            wvd_path=self.settings.wvd_path,
            license_url=options.get("license_url"),
            kid=options.get("pssh"),
            parent=self,
        )
        self.grab_worker.state_changed.connect(self._on_job_state)
        self.grab_worker.progress.connect(self._on_job_progress)
        self.grab_worker.error.connect(self._on_job_error)
        self.grab_worker.finished.connect(self._on_job_finished)
        self.grab_worker.start()

    def _cancel_download(self) -> None:
        if self.grab_worker and self.grab_worker.isRunning():
            self.grab_worker.cancel()
            self.log.add("Cancelación solicitada.", "warning")

    def _on_job_state(self, state: str, event: dict) -> None:
        pct = event.get("percent")
        msg = event.get("message", "")
        self.download_view.set_phase(state, pct, msg)
        self.log.add(f"[{state}] {msg}", "info")

    def _on_job_progress(self, message: str, percent, event: dict) -> None:
        speed = event.get("speed", "")
        eta = event.get("eta", "")
        self.download_view.set_speed_eta(speed, eta)

    def _on_job_error(self, event: dict) -> None:
        code = event.get("code", "error")
        msg = event.get("user_message_es", "Error.")
        fix = event.get("suggested_fix", "")
        self.download_view.finish_job(False, msg)
        self.status.show_status("error", msg, fix)
        self.log.add(f"Error ({code}): {msg}", "error")
        self.toast_mgr.show("error", "Descarga falló", msg)

    def _on_job_finished(self, result) -> None:
        if result.ok:
            self.download_view.finish_job(True, "")
            self.status.show_status(
                "success", "Descarga completada.",
                f"Guardado en: {result.output_path}",
            )
            self.log.add(f"Descarga OK: {result.output_path}", "success")
            self.toast_mgr.show(
                "success", "Descarga completada", str(result.output_path)
            )
        else:
            self.download_view.finish_job(
                False, result.error.user_message_es if result.error else "Falló"
            )
        self.grab_worker = None

    # ------------------------------------------------------------------ watch flow
    def _toggle_watcher(self, armed: bool) -> None:
        if armed:
            self._start_watcher()
        else:
            self._stop_watcher()

    def _start_watcher(self) -> None:
        if self.watch_worker and self.watch_worker.isRunning():
            return
        self.log.add("Vigilancia iniciada.", "info")
        self.watch_worker = WatchWorker(
            settings=self.settings,
            state_path=self.settings.state_path(),
            parent=self,
        )
        self.watch_worker.match_found.connect(self._on_match)
        self.watch_worker.session_expired.connect(self._on_session_expired)
        self.watch_worker.error.connect(self._on_watch_error)
        self.watch_worker.polled.connect(self._on_polled)
        self.watch_worker.start()

    def _stop_watcher(self) -> None:
        if self.watch_worker:
            self.watch_worker.stop()
            self.watch_worker = None
        self.watch_view.set_armed(False)
        self.log.add("Vigilancia detenida.", "info")

    def _watch_config_changed(self, poll: int, start_h: int, end_h: int, auto: bool) -> None:
        self.settings.poll_interval = poll
        self.settings.active_hours_start = start_h
        self.settings.active_hours_end = end_h
        self.settings.auto_download = auto
        self.settings.save_config()
        if self.watch_worker:
            self.watch_worker.settings = self.settings

    def _on_match(self, event: dict) -> None:
        guid = event.get("guid", "")
        title = event.get("title", "")
        date = event.get("date", "")
        thumbnail = event.get("thumbnail", "")
        url = event.get("url", "")
        desc = event.get("description", "")
        score = event.get("score", 0)

        self.toast_mgr.show(
            "success",
            f"Coincidencia: {title or guid}",
            f"{date}  (score {score})",
        )
        self.notifier.notify_match(
            title=title or guid,
            episode_date=date or "",
            guid=guid,
            thumbnail=thumbnail or None,
            episode_url=url or None,
        )
        self.watch_view.add_match(guid, title, date, desc, thumbnail, url)
        self.log.add(f"Coincidencia: {title} ({date}) score={score}", "success")
        self.status.show_status(
            "success", "Nueva coincidencia", f"{title} — {date}"
        )

    def _on_session_expired(self, message: str) -> None:
        self.toast_mgr.show("warning", "Sesión expirada", message)
        self.status.show_status("warning", "Sesión expirada", message)
        self.log.add(f"Sesión expirada: {message}", "warning")

    def _on_watch_error(self, event: dict) -> None:
        kind = event.get("kind", "error")
        msg = event.get("message", "")
        self.log.add(f"Vigilancia ({kind}): {msg}", "error")
        if kind not in ("backoff", "outside_active_hours"):
            self.toast_mgr.show("error", "Error de vigilancia", msg)

    def _on_polled(self, summary: dict) -> None:
        pass

    def _download_match(self, guid: str, url: str) -> None:
        self._switch(0)
        self._start_download(
            url,
            str(self.settings.output_dir),
            {"quality": "Best", "license_url": None, "pssh": None, "headers": None},
        )
        self.log.add(f"Descargando coincidencia {guid}", "info")

    def _dismiss_match(self, guid: str) -> None:
        self.watch_view.remove_match(guid)
        self.log.add(f"Coincidencia descartada: {guid}", "info")

    # ------------------------------------------------------------------ device flow
    def _on_device_cookies(self, path: str) -> None:
        self.settings.cookies_path = Path(path)
        self.settings.save_config()
        self.settings_view.load_settings(self.settings)
        self.welcome_view.refresh_status(
            self._binaries_ok(),
            bool(self.settings.cookies_path and self.settings.cookies_path.exists()),
            bool(self.settings.wvd_path and self.settings.wvd_path.exists()),
        )
        self._refresh_header_status()
        self.status.show_status("success", "Cookies vinculadas.", path)
        self.log.add(f"Cookies vinculadas desde dispositivo: {path}", "success")

    def _on_device_wvd(self, path: str) -> None:
        self.settings.wvd_path = Path(path)
        self.settings.save_config()
        self.settings_view.load_settings(self.settings)
        self.welcome_view.refresh_status(
            self._binaries_ok(),
            bool(self.settings.cookies_path and self.settings.cookies_path.exists()),
            bool(self.settings.wvd_path and self.settings.wvd_path.exists()),
        )
        self._refresh_header_status()
        self.status.show_status("success", ".wvd vinculado.", path)
        self.log.add(f".wvd vinculado desde dispositivo: {path}", "success")

    # ------------------------------------------------------------------ settings flow
    def _save_settings(self, data: dict) -> None:
        if data.get("cookies_path"):
            self.settings.cookies_path = Path(data["cookies_path"])
        if data.get("wvd_path"):
            self.settings.wvd_path = Path(data["wvd_path"])
        if data.get("output_dir"):
            self.settings.output_dir = Path(data["output_dir"])
        self.settings.retention_days = int(data.get("retention_days", 30))
        self.settings.save_config()

        # Ajustes solo de UI (no pertenecen a AppSettings): persisto en QSettings.
        ui = QSettings(ORG, APP)
        ui.setValue(
            "ui/output_template", data.get("output_template", "AllaTu_{date}_{slug}")
        )
        ui.setValue("ui/webhook_url", data.get("webhook_url") or "")
        ui.setValue("ui/start_minimized", bool(data.get("start_minimized")))

        self.notifier = Notifier(
            app_id="Allatu Grabber",
            webhook_url=data.get("webhook_url") or None,
        )
        self._watch_config_changed(
            self.settings.poll_interval,
            self.settings.active_hours_start,
            self.settings.active_hours_end,
            self.settings.auto_download,
        )
        self.settings_view.load_settings(self.settings)
        self._refresh_header_status()
        self.welcome_view.refresh_status(
            self._binaries_ok(),
            bool(self.settings.cookies_path and self.settings.cookies_path.exists()),
            bool(self.settings.wvd_path and self.settings.wvd_path.exists()),
        )
        self.status.show_status("success", "Ajustes guardados.")
        self._apply_ui_settings_to_view()
        self.log.add("Ajustes guardados.", "success")

    def _apply_ui_settings_to_view(self) -> None:
        ui = QSettings(ORG, APP)
        self.settings_view.template_edit.setText(
            ui.value("ui/output_template", "AllaTu_{date}_{slug}")
            or "AllaTu_{date}_{slug}"
        )
        self.settings_view.webhook_edit.setText(ui.value("ui/webhook_url", "") or "")
        self.settings_view.tray_cb.setChecked(
            ui.value("ui/start_minimized", False, bool)
        )

    def _import_cookies(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        path, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar cookies.txt", str(Path.home()), "Text (*.txt)"
        )
        if not path:
            return
        # validate format (lightweight)
        try:
            text = Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            self.settings_view.set_cookies_state(path, False)
            self.status.show_status("error", "No se pudo leer el archivo.", str(exc))
            return
        valid = any(
            len(line.split("\t")) >= 7
            for line in text.splitlines()
            if line.strip() and not line.startswith("#")
        )
        if not valid:
            self.settings_view.set_cookies_state(path, False)
            self.status.show_status(
                "error", "Formato no válido", "Se esperaba cookies.txt (Netscape)."
            )
            return
        # copy to config dir
        cfg_dir = self.settings.config_dir()
        cfg_dir.mkdir(parents=True, exist_ok=True)
        dest = cfg_dir / "cookies.txt"
        try:
            dest.write_bytes(Path(path).read_bytes())
        except OSError as exc:
            self.settings_view.set_cookies_state(path, False)
            self.status.show_status("error", "No se pudo copiar las cookies.", str(exc))
            return
        self.settings.cookies_path = dest
        self.settings.save_config()
        self.settings_view.set_cookies_state(str(dest), True)
        self._refresh_header_status()
        self.welcome_view.refresh_status(
            self._binaries_ok(),
            bool(self.settings.cookies_path and self.settings.cookies_path.exists()),
            bool(self.settings.wvd_path and self.settings.wvd_path.exists()),
        )
        self.status.show_status("success", "Cookies importadas.", str(dest))
        self.log.add(f"Cookies importadas en {dest}", "success")

    def _choose_wvd(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        path, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar .wvd", str(Path.home()), "Widevine (*.wvd)"
        )
        if path:
            self.settings.wvd_path = Path(path)
            self.settings.save_config()
            self.settings_view.load_settings(self.settings)
            self._refresh_header_status()
            self.welcome_view.refresh_status(
                self._binaries_ok(),
                bool(self.settings.cookies_path and self.settings.cookies_path.exists()),
                bool(self.settings.wvd_path and self.settings.wvd_path.exists()),
            )
            self.status.show_status("success", ".wvd configurado.", path)

    def _choose_output(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        folder = QFileDialog.getExistingDirectory(
            self, "Seleccionar carpeta de salida", str(self.settings.output_dir)
        )
        if folder:
            self.settings.output_dir = Path(folder)
            self.settings.save_config()
            self.settings_view.load_settings(self.settings)
            self.download_view.folder_edit.setText(folder)
            self.status.show_status("success", "Carpeta de salida actualizada.", folder)

    # ------------------------------------------------------------------ tray
    def _setup_tray(self) -> None:
        self.tray = QSystemTrayIcon(icon("download"), self)
        self.tray.setToolTip("Allatu Grabber")
        menu = QMenu(self)
        act_open = menu.addAction("Abrir")
        act_open.triggered.connect(self.showNormal)
        self.act_pause = menu.addAction("Pausar vigilancia")
        self.act_pause.triggered.connect(self._toggle_watcher_from_tray)
        menu.addSeparator()
        act_quit = menu.addAction("Salir")
        act_quit.triggered.connect(self._quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason) -> None:
        from PySide6.QtWidgets import QSystemTrayIcon

        if reason == QSystemTrayIcon.Trigger:
            self.showNormal()
            self.raise_()
            self.activateWindow()

    def _toggle_watcher_from_tray(self) -> None:
        armed = self.watch_view.is_armed()
        self.watch_view.set_armed(not armed)
        self.act_pause.setText(
            "Reanudar vigilancia" if not armed else "Pausar vigilancia"
        )

    def _quit(self) -> None:
        if self.grab_worker and self.grab_worker.isRunning():
            QMessageBox.warning(
                self,
                "Descarga en curso",
                "Hay una descarga en curso. Cáncelala antes de salir.",
            )
            return
        if self.watch_worker and self.watch_worker.isRunning():
            self.watch_worker.stop()
        QApplication.instance().quit()

    # ------------------------------------------------------------------ persistence
    def _save_state(self) -> None:
        s = QSettings(ORG, APP)
        s.setValue("geometry", self.saveGeometry())
        s.setValue("currentView", self.stack.currentIndex())

    def _restore_state(self) -> None:
        s = QSettings(ORG, APP)
        geom = s.value("geometry")
        if geom is not None:
            self.restoreGeometry(geom)
        view = s.value("currentView", 0, int)
        self._switch(int(view))

    # ------------------------------------------------------------------ window events
    def closeEvent(self, event) -> None:  # noqa: N802 - nombre impuesto por Qt
        self._save_state()
        if not self.tray.isVisible():
            event.accept()
            return
        # minimize to tray; keep background jobs running
        event.ignore()
        self.hide()
        self.toast_mgr.show(
            "info", "Allatu Grabber", "Minimizado a la bandeja del sistema."
        )

    def showEvent(self, event) -> None:  # noqa: N802 - nombre impuesto por Qt
        super().showEvent(event)
