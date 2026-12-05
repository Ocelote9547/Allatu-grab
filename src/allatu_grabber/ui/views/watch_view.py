"""Watch view: keyword matching, poll schedule, armed toggle, match list."""

from __future__ import annotations

from PySide6 import QtCore, QtGui, QtNetwork, QtWidgets

from ...listing import Episode
from ..theme import ACCENT, MUTED
from ..widgets.episode_row import EpisodeRow
from ..widgets.status_chip import StatusChip


class WatchView(QtWidgets.QWidget):
    """View for watching the episode listing for contestant matches."""

    armed_toggled = QtCore.Signal(bool)
    poll_interval_changed = QtCore.Signal(int)
    active_hours_changed = QtCore.Signal(int, int)
    notify_only_changed = QtCore.Signal(bool)
    auto_download_changed = QtCore.Signal(bool)
    poll_once_requested = QtCore.Signal()
    download_episode = QtCore.Signal(Episode)
    dismiss_episode = QtCore.Signal(Episode)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)

        # ---- Keyword chips
        kw_row = QtWidgets.QHBoxLayout()
        kw_row.setSpacing(8)
        kw_row.addWidget(QtWidgets.QLabel("Coincide cuando:"))
        self._kw_keyword = StatusChip("text", "Marc")
        self._kw_location = StatusChip("text", "Lleida / Lérida")
        kw_row.addWidget(self._kw_keyword)
        kw_row.addWidget(self._kw_location)
        kw_row.addStretch(1)
        root.addLayout(kw_row)

        # ---- Schedule row
        sched = QtWidgets.QHBoxLayout()
        sched.setSpacing(16)
        sched.addWidget(QtWidgets.QLabel("Intervalo de sondeo:"))
        self._poll_spin = QtWidgets.QSpinBox()
        self._poll_spin.setRange(60, 3600)
        self._poll_spin.setSuffix(" s")
        self._poll_spin.setValue(300)
        self._poll_spin.valueChanged.connect(self.poll_interval_changed.emit)
        sched.addWidget(self._poll_spin)

        sched.addWidget(QtWidgets.QLabel("Horario activo:"))
        self._start_time = QtWidgets.QTimeEdit(QtCore.QTime(8, 0))
        self._start_time.setDisplayFormat("HH:mm")
        self._start_time.timeChanged.connect(
            lambda _: self.active_hours_changed.emit(self._start_time.hour(), self._end_time.hour())
        )
        sched.addWidget(self._start_time)
        sched.addWidget(QtWidgets.QLabel("a"))
        self._end_time = QtWidgets.QTimeEdit(QtCore.QTime(23, 0))
        self._end_time.setDisplayFormat("HH:mm")
        self._end_time.timeChanged.connect(
            lambda _: self.active_hours_changed.emit(self._start_time.hour(), self._end_time.hour())
        )
        sched.addWidget(self._end_time)
        sched.addStretch(1)
        root.addLayout(sched)

        # ---- Switches row
        switches = QtWidgets.QHBoxLayout()
        switches.setSpacing(24)
        self._notify_chk = QtWidgets.QCheckBox("Notificar coincidencias")
        self._notify_chk.setChecked(True)
        self._notify_chk.stateChanged.connect(
            lambda s: self.notify_only_changed.emit(s == QtCore.Qt.Checked)
        )
        switches.addWidget(self._notify_chk)

        self._auto_dl_chk = QtWidgets.QCheckBox("Descarga automática")
        self._auto_dl_chk.setChecked(False)
        self._auto_dl_chk.stateChanged.connect(
            lambda s: self.auto_download_changed.emit(s == QtCore.Qt.Checked)
        )
        switches.addWidget(self._auto_dl_chk)
        switches.addStretch(1)
        root.addLayout(switches)

        # ---- Armed toggle (big)
        arm_row = QtWidgets.QHBoxLayout()
        arm_row.setSpacing(12)
        self._armed_label = QtWidgets.QLabel("Vigilancia detenida")
        self._armed_label.setStyleSheet("color: #8B939E; font-size: 14px; font-weight: 600;")
        arm_row.addWidget(self._armed_label)
        arm_row.addStretch(1)
        self._arm_btn = QtWidgets.QPushButton("Armado")
        self._arm_btn.setObjectName("primary")
        self._arm_btn.setMinimumHeight(52)
        self._arm_btn.setMinimumWidth(160)
        self._arm_btn.setCheckable(True)
        self._arm_btn.clicked.connect(self._on_armed_clicked)
        arm_row.addWidget(self._arm_btn)
        root.addLayout(arm_row)

        # ---- Matches list
        root.addWidget(QtWidgets.QLabel("Coincidencias esta sesión"))
        self._list = QtWidgets.QListWidget()
        self._list.setSpacing(6)
        self._list.setAlternatingRowColors(False)
        root.addWidget(self._list, 1)

        # Empty state overlay
        self._empty = QtWidgets.QWidget()
        elay = QtWidgets.QVBoxLayout(self._empty)
        elay.setAlignment(QtCore.Qt.AlignCenter)
        icon = QtWidgets.QLabel("📭")
        icon.setStyleSheet("font-size: 48px;")
        icon.setAlignment(QtCore.Qt.AlignCenter)
        elay.addWidget(icon)
        title = QtWidgets.QLabel("Sin coincidencias todavía")
        title.setStyleSheet("color: #E6E8EB; font-size: 16px; font-weight: 700;")
        title.setAlignment(QtCore.Qt.AlignCenter)
        elay.addWidget(title)
        sub = QtWidgets.QLabel(
            "Armá la vigilancia para que aparezcan aquí los episodios que coincidan con Marc + Lleida/Lérida."
        )
        sub.setStyleSheet(f"color: {MUTED}; font-size: 13px;")
        sub.setAlignment(QtCore.Qt.AlignCenter)
        sub.setWordWrap(True)
        elay.addWidget(sub)
        self._empty.setVisible(False)
        root.addWidget(self._empty)

        # Thumbnail network loader
        self._nam = QtNetwork.QNetworkAccessManager(self)
        self._nam.finished.connect(self._on_thumbnail_loaded)
        self._pending_thumbs: dict[int, QtCore.QUrl] = {}

    # ------------------------------------------------------------------ public API
    def set_armed(self, armed: bool) -> None:
        self._arm_btn.setChecked(armed)
        self._arm_btn.setText("Desarmar" if armed else "Armado")
        self._arm_btn.setObjectName("danger" if armed else "primary")
        # Re-polish style
        self._arm_btn.style().unpolish(self._arm_btn)
        self._arm_btn.style().polish(self._arm_btn)
        self._armed_label.setText("Vigilancia armada" if armed else "Vigilancia detenida")
        self._armed_label.setStyleSheet(
            f"color: {ACCENT if armed else MUTED}; font-size: 14px; font-weight: 600;"
        )

    def add_match(self, episode: Episode) -> None:
        self._empty.setVisible(False)
        row = EpisodeRow(episode)
        item = QtWidgets.QListWidgetItem()
        item.setSizeHint(row.sizeHint())
        self._list.addItem(item)
        self._list.setItemWidget(item, row)
        row.download_requested.connect(self.download_episode.emit)
        row.dismiss_requested.connect(self._on_dismiss)

    def clear_matches(self) -> None:
        self._list.clear()
        self._empty.setVisible(self._list.count() == 0)

    def set_poll_interval(self, seconds: int) -> None:
        blocker = QtCore.QSignalBlocker(self._poll_spin)
        self._poll_spin.setValue(seconds)
        del blocker

    def set_active_hours(self, start: int, end: int) -> None:
        start_blocker = QtCore.QSignalBlocker(self._start_time)
        end_blocker = QtCore.QSignalBlocker(self._end_time)
        self._start_time.setTime(QtCore.QTime(start, 0))
        self._end_time.setTime(QtCore.QTime(end, 0))
        del start_blocker, end_blocker

    def set_auto_download(self, enabled: bool) -> None:
        blocker = QtCore.QSignalBlocker(self._auto_dl_chk)
        self._auto_dl_chk.setChecked(enabled)
        del blocker

    def set_notify_only(self, enabled: bool) -> None:
        blocker = QtCore.QSignalBlocker(self._notify_chk)
        self._notify_chk.setChecked(enabled)
        del blocker

    # ------------------------------------------------------------------ internal
    def _on_armed_clicked(self, checked: bool) -> None:
        self.armed_toggled.emit(checked)

    def _on_dismiss(self, episode: Episode) -> None:
        self.dismiss_episode.emit(episode)
        # Remove row from list
        for i in range(self._list.count()):
            item = self._list.item(i)
            widget = self._list.itemWidget(item)
            if isinstance(widget, EpisodeRow) and widget.episode.guid == episode.guid:
                self._list.takeItem(i)
                break
        if self._list.count() == 0:
            self._empty.setVisible(True)

    # ------------------------------------------------------------------ thumbnails
    def load_thumbnail(self, row: EpisodeRow, url: str) -> None:
        if not url:
            return
        qurl = QtCore.QUrl(url)
        row_id = id(row)
        self._pending_thumbs[row_id] = qurl
        self._nam.get(QtNetwork.QNetworkRequest(qurl))

    def _on_thumbnail_loaded(self, reply: QtNetwork.QNetworkReply) -> None:
        url = reply.request().url()
        if reply.error() != QtNetwork.QNetworkReply.NoError:
            reply.deleteLater()
            return
        data = reply.readAll()
        pixmap = QtGui.QPixmap()
        pixmap.loadFromData(data)
        reply.deleteLater()
        # Find the row waiting for this url
        for row_id, qurl in list(self._pending_thumbs.items()):
            if qurl.toString() == url.toString():
                del self._pending_thumbs[row_id]
                for i in range(self._list.count()):
                    widget = self._list.itemWidget(self._list.item(i))
                    if isinstance(widget, EpisodeRow) and id(widget) == row_id:
                        widget.set_thumbnail(pixmap)
                        break
                break
