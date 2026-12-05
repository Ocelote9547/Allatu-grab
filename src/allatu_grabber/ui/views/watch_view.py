"""Vista de vigilancia: coincidencia, horario, armado y lista de coincidencias."""

from __future__ import annotations

from PySide6 import QtCore, QtNetwork, QtWidgets

from ...listing import Episode
from ..theme import ICONS_DIR, MUTED
from ..widgets.episode_row import EpisodeRow
from ..widgets.status_chip import StatusChip
from ..widgets.switch import ToggleSwitch


class WatchView(QtWidgets.QWidget):
    armed_toggled = QtCore.Signal(bool)
    poll_interval_changed = QtCore.Signal(int)
    active_hours_changed = QtCore.Signal(int, int)
    auto_download_changed = QtCore.Signal(bool)
    download_episode = QtCore.Signal(object)
    dismiss_episode = QtCore.Signal(object)

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._pending: dict[int, str] = {}
        self._nam = QtNetwork.QNetworkAccessManager(self)
        self._nam.finished.connect(self._on_thumb)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)

        chips = QtWidgets.QHBoxLayout()
        chips.setSpacing(8)
        chips.addWidget(QtWidgets.QLabel("Coincide cuando:"))
        chips.addWidget(StatusChip("text", "Marc"))
        chips.addWidget(StatusChip("text", "Lleida / Lérida"))
        chips.addStretch(1)
        root.addLayout(chips)

        sched = QtWidgets.QHBoxLayout()
        sched.setSpacing(12)
        sched.addWidget(QtWidgets.QLabel("Intervalo:"))
        self._poll = QtWidgets.QSpinBox()
        self._poll.setRange(60, 3600)
        self._poll.setSuffix(" s")
        self._poll.valueChanged.connect(self.poll_interval_changed.emit)
        sched.addWidget(self._poll)
        sched.addWidget(QtWidgets.QLabel("Horario:"))
        self._start = QtWidgets.QTimeEdit(QtCore.QTime(8, 0))
        self._start.setDisplayFormat("HH:mm")
        self._end = QtWidgets.QTimeEdit(QtCore.QTime(23, 0))
        self._end.setDisplayFormat("HH:mm")
        for widget in (self._start, self._end):
            widget.timeChanged.connect(
                lambda _: self.active_hours_changed.emit(self._start.hour(), self._end.hour())
            )
        sched.addWidget(self._start)
        sched.addWidget(QtWidgets.QLabel("a"))
        sched.addWidget(self._end)
        sched.addStretch(1)
        root.addLayout(sched)

        toggles = QtWidgets.QHBoxLayout()
        toggles.setSpacing(24)
        self._auto = ToggleSwitch()
        self._auto.toggled.connect(self.auto_download_changed.emit)
        toggles.addWidget(self._auto)
        self._auto_label = QtWidgets.QLabel("Descarga automática")
        toggles.addWidget(self._auto_label)
        toggles.addStretch(1)
        root.addLayout(toggles)

        arm = QtWidgets.QHBoxLayout()
        self._arm_state = QtWidgets.QLabel("Vigilancia detenida")
        self._arm_state.setStyleSheet(f"color: {MUTED}; font-size: 14px; font-weight: 600;")
        arm.addWidget(self._arm_state)
        arm.addStretch(1)
        self._arm_btn = QtWidgets.QPushButton("Armar")
        self._arm_btn.setObjectName("primary")
        self._arm_btn.setMinimumSize(160, 52)
        self._arm_btn.setCheckable(True)
        self._arm_btn.toggled.connect(self.armed_toggled.emit)
        arm.addWidget(self._arm_btn)
        root.addLayout(arm)

        root.addWidget(QtWidgets.QLabel("Coincidencias de esta sesión"))
        self._list = QtWidgets.QListWidget()
        self._list.setSpacing(6)
        root.addWidget(self._list, 1)

        self._empty = QtWidgets.QWidget()
        empty_layout = QtWidgets.QVBoxLayout(self._empty)
        empty_layout.setAlignment(QtCore.Qt.AlignCenter)
        icon = QtWidgets.QLabel()
        icon.setPixmap(QtGui_icon("watch"))
        icon.setAlignment(QtCore.Qt.AlignCenter)
        empty_layout.addWidget(icon)
        title = QtWidgets.QLabel("Sin coincidencias todavía")
        title.setStyleSheet("font-size: 16px; font-weight: 700;")
        title.setAlignment(QtCore.Qt.AlignCenter)
        empty_layout.addWidget(title)
        hint = QtWidgets.QLabel(
            "Arma la vigilancia para que aparezcan aquí los episodios de Marc en Lleida."
        )
        hint.setStyleSheet(f"color: {MUTED};")
        hint.setAlignment(QtCore.Qt.AlignCenter)
        hint.setWordWrap(True)
        empty_layout.addWidget(hint)
        root.addWidget(self._empty)
        self._empty.setVisible(True)

    # ------------------------------------------------------------------ API
    def set_armed(self, armed: bool) -> None:
        self._arm_btn.blockSignals(True)
        self._arm_btn.setChecked(armed)
        self._arm_btn.blockSignals(False)
        self._arm_btn.setText("Desarmar" if armed else "Armar")
        self._arm_state.setText("Vigilancia armada" if armed else "Vigilancia detenida")

    def add_match(self, episode: Episode) -> None:
        self._empty.setVisible(False)
        row = EpisodeRow(episode)
        item = QtWidgets.QListWidgetItem()
        item.setSizeHint(row.sizeHint())
        self._list.addItem(item)
        self._list.setItemWidget(item, row)
        row.download_requested.connect(self.download_episode.emit)
        row.dismiss_requested.connect(self._dismiss)
        if episode.thumbnail_url:
            self._pending[id(row)] = episode.thumbnail_url
            self._nam.get(QtNetwork.QNetworkRequest(QtCore.QUrl(episode.thumbnail_url)))

    def set_poll_interval(self, seconds: int) -> None:
        self._poll.blockSignals(True)
        self._poll.setValue(seconds)
        self._poll.blockSignals(False)

    def set_active_hours(self, start: int, end: int) -> None:
        self._start.setTime(QtCore.QTime(start, 0))
        self._end.setTime(QtCore.QTime(end, 0))

    def set_auto_download(self, enabled: bool) -> None:
        self._auto.blockSignals(True)
        self._auto.setChecked(enabled)
        self._auto.blockSignals(False)

    # ------------------------------------------------------------------ interno
    def _dismiss(self, episode: Episode) -> None:
        self.dismiss_episode.emit(episode)
        for index in range(self._list.count()):
            widget = self._list.itemWidget(self._list.item(index))
            if isinstance(widget, EpisodeRow) and widget.episode.guid == episode.guid:
                self._list.takeItem(index)
                break
        self._empty.setVisible(self._list.count() == 0)

    def _on_thumb(self, reply: QtNetwork.QNetworkReply) -> None:
        url = reply.request().url().toString()
        if reply.error() == QtNetwork.QNetworkReply.NoError:
            pixmap = QtGui_pixmap(reply.readAll())
            for row_id, pending in list(self._pending.items()):
                if pending != url:
                    continue
                del self._pending[row_id]
                for index in range(self._list.count()):
                    widget = self._list.itemWidget(self._list.item(index))
                    if isinstance(widget, EpisodeRow) and id(widget) == row_id:
                        widget.set_thumbnail(pixmap)
                        break
        reply.deleteLater()


def QtGui_icon(name: str) -> object:
    from PySide6 import QtGui

    return QtGui.QPixmap(str(ICONS_DIR / f"{name}.svg"))


def QtGui_pixmap(data: bytes) -> object:
    from PySide6 import QtGui

    pixmap = QtGui.QPixmap()
    pixmap.loadFromData(data)
    return pixmap
