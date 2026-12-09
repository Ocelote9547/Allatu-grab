"""Watch view: keyword chips, poll config, armed toggle, matches list."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..widgets import Chip, DangerButton, EmptyState, PrimaryButton, SecondaryButton


class MatchRow(QWidget):
    """One match row: thumbnail, date, snippet, Download / Dismiss."""

    download_clicked = Signal(str, str)  # guid, url
    dismiss_clicked = Signal(str)  # guid

    def __init__(self, guid: str, title: str, date: str, description: str,
                 thumbnail: str, url: str, parent=None) -> None:
        super().__init__(parent)
        self.guid = guid
        self.url = url
        self.setObjectName("Surface")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(12)

        self.thumb_lbl = QLabel()
        self.thumb_lbl.setFixedSize(64, 36)
        self.thumb_lbl.setScaledContents(True)
        self.thumb_lbl.setStyleSheet(
            "background:#131821;border:1px solid #232A33;border-radius:8px;"
        )
        if thumbnail:
            pix = QPixmap(thumbnail)
            if not pix.isNull():
                self.thumb_lbl.setPixmap(
                    pix.scaled(
                        64, 36,
                        Qt.KeepAspectRatioByExpanding,
                        Qt.SmoothTransformation,
                    )
                )

        info = QVBoxLayout()
        info.setSpacing(4)
        self.title_lbl = QLabel(title or "Sin título")
        self.title_lbl.setObjectName("Value")
        self.date_lbl = QLabel(date or "")
        self.date_lbl.setObjectName("Muted")
        self.desc_lbl = QLabel(description or "")
        self.desc_lbl.setObjectName("Hint")
        self.desc_lbl.setWordWrap(True)
        self.desc_lbl.setMaximumHeight(44)
        info.addWidget(self.title_lbl)
        info.addWidget(self.date_lbl)
        info.addWidget(self.desc_lbl)

        btn_lay = QHBoxLayout()
        btn_lay.setSpacing(8)
        self.dl_btn = SecondaryButton("Descargar")
        self.dl_btn.setFixedWidth(96)
        self.dl_btn.clicked.connect(
            lambda: self.download_clicked.emit(self.guid, self.url)
        )
        self.dismiss_btn = DangerButton("Descartar")
        self.dismiss_btn.setFixedWidth(96)
        self.dismiss_btn.clicked.connect(lambda: self.dismiss_clicked.emit(self.guid))
        btn_lay.addWidget(self.dl_btn)
        btn_lay.addWidget(self.dismiss_btn)
        btn_lay.addStretch(1)

        lay.addWidget(self.thumb_lbl)
        lay.addLayout(info, 1)
        lay.addLayout(btn_lay)


class WatchView(QWidget):
    """Watch view.

    Emits:
        toggle_watcher(bool armed)
        config_changed(int poll_interval, int start_h, int end_h, bool auto_download)
        download_match(str guid, str url)
        dismiss_match(str guid)
    """

    toggle_watcher = Signal(bool)
    config_changed = Signal(int, int, int, bool)
    download_match = Signal(str, str)
    dismiss_match = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.armed = False
        self._build_ui()

    # ------------------------------------------------------------------ build
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(14)

        # ----- keyword chips -----
        kw_frame = QFrame()
        kw_frame.setObjectName("Card")
        kw_lay = QVBoxLayout(kw_frame)
        kw_lay.setContentsMargins(16, 14, 16, 14)
        kw_lay.setSpacing(10)

        target_title = QLabel("Objetivo de vigilancia")
        target_title.setObjectName("SectionLabel")
        kw_lay.addWidget(target_title)

        target_row = QHBoxLayout()
        target_row.setSpacing(10)
        target_row.addWidget(QLabel("Buscar coincidencias para"))
        self.chip_marc = Chip("Marc", "success")
        self.chip_loc = Chip("Lleida", "success")
        target_row.addWidget(self.chip_marc)
        target_row.addWidget(self.chip_loc)
        target_row.addStretch(1)
        target_row.addWidget(QLabel("en la misma descripción"))
        kw_lay.addLayout(target_row)

        root.addWidget(kw_frame)

        # ----- config -----
        cfg = QFrame()
        cfg.setObjectName("Card")
        cl = QVBoxLayout(cfg)
        cl.setContentsMargins(16, 14, 16, 14)
        cl.setSpacing(12)

        row1 = QHBoxLayout()
        row1.setSpacing(16)
        row1.addWidget(QLabel("Intervalo de sondeo (s):"))
        self.poll_spin = QSpinBox()
        self.poll_spin.setRange(30, 3600)
        self.poll_spin.setValue(300)
        self.poll_spin.setFixedWidth(100)
        row1.addWidget(self.poll_spin)
        row1.addWidget(QLabel("Horario activo:"))
        self.start_spin = QSpinBox()
        self.start_spin.setRange(0, 23)
        self.start_spin.setValue(8)
        self.start_spin.setFixedWidth(60)
        row1.addWidget(self.start_spin)
        row1.addWidget(QLabel("a"))
        self.end_spin = QSpinBox()
        self.end_spin.setRange(0, 23)
        self.end_spin.setValue(22)
        self.end_spin.setFixedWidth(60)
        row1.addWidget(self.end_spin)
        row1.addStretch(1)
        cl.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(12)
        self.auto_cb = QCheckBox("Descargar automáticamente al hacer coincidencia")
        self.auto_cb.setChecked(False)
        row2.addWidget(self.auto_cb)
        row2.addStretch(1)
        cl.addLayout(row2)

        self.poll_spin.valueChanged.connect(self._emit_config)
        self.start_spin.valueChanged.connect(self._emit_config)
        self.end_spin.valueChanged.connect(self._emit_config)
        self.auto_cb.toggled.connect(self._emit_config)
        root.addWidget(cfg)

        # ----- armed toggle -----
        self.arm_btn = PrimaryButton("Activar vigilancia")
        self.arm_btn.setFixedHeight(52)
        self.arm_btn.clicked.connect(self._toggle_armed)
        root.addWidget(self.arm_btn)

        # ----- status chip -----
        self.status = Chip("", "muted")
        root.addWidget(self.status)

        # ----- matches list -----
        root.addWidget(QLabel("Coincidencias esta sesión:"))
        self.list = QListWidget()
        self.list.setMinimumHeight(240)
        root.addWidget(self.list, 1)

        self.empty = EmptyState(
            "watch",
            "Sin coincidencias todavía",
            "La vigilancia aparecerá aquí cuando se detecte un episodio con "
            "Marc + Lleida.",
        )
        self.list.hide()
        self.empty.show()
        root.addWidget(self.empty)

    # ------------------------------------------------------------------ slots
    def _toggle_armed(self) -> None:
        self.armed = not self.armed
        if self.armed:
            self.arm_btn.setText("Detener vigilancia")
            self.arm_btn.setObjectName("Danger")
            self.arm_btn.style().unpolish(self.arm_btn)
            self.arm_btn.style().polish(self.arm_btn)
            self.status.setText("Vigilancia armada.")
            self.status.setProperty("severity", "success")
        else:
            self.arm_btn.setText("Activar vigilancia")
            self.arm_btn.setObjectName("Primary")
            self.arm_btn.style().unpolish(self.arm_btn)
            self.arm_btn.style().polish(self.arm_btn)
            self.status.setText("Vigilancia inactiva.")
            self.status.setProperty("severity", "muted")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.show()
        self.toggle_watcher.emit(self.armed)

    def _emit_config(self) -> None:
        self.config_changed.emit(
            self.poll_spin.value(),
            self.start_spin.value(),
            self.end_spin.value(),
            self.auto_cb.isChecked(),
        )

    # ------------------------------------------------------------------ public API
    def set_armed(self, armed: bool) -> None:
        if armed == self.armed:
            return
        self._toggle_armed()

    def is_armed(self) -> bool:
        return self.armed

    def set_status(self, message: str, severity: str = "muted") -> None:
        self.status.setText(message)
        self.status.setProperty("severity", severity)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.show()

    def add_match(self, guid: str, title: str, date: str, description: str,
                  thumbnail: str, url: str) -> None:
        """Add a match row (dedup by guid)."""
        for i in range(self.list.count()):
            item = self.list.item(i)
            row = self.list.itemWidget(item)
            if row and row.guid == guid:
                return  # already present
        item = QListWidgetItem()
        item.setSizeHint(QSize(0, 104))
        row = MatchRow(guid, title, date, description, thumbnail, url)
        row.download_clicked.connect(self.download_match.emit)
        row.dismiss_clicked.connect(self.dismiss_match.emit)
        self.list.addItem(item)
        self.list.setItemWidget(item, row)
        self.empty.hide()
        self.list.show()

    def clear_matches(self) -> None:
        self.list.clear()
        self.list.hide()
        self.empty.show()

    def remove_match(self, guid: str) -> None:
        for i in range(self.list.count()):
            item = self.list.item(i)
            row = self.list.itemWidget(item)
            if row and row.guid == guid:
                self.list.takeItem(i)
                if self.list.count() == 0:
                    self.list.hide()
                    self.empty.show()
                return

    def load_settings(self, settings) -> None:
        self.poll_spin.setValue(int(getattr(settings, "poll_interval", 300)))
        self.start_spin.setValue(int(getattr(settings, "active_hours_start", 8)))
        self.end_spin.setValue(int(getattr(settings, "active_hours_end", 22)))
        self.auto_cb.setChecked(bool(getattr(settings, "auto_download", False)))
