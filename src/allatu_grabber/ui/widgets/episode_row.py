"""A single episode row in the Watch view (thumbnail, date, snippet, actions)."""

from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets

from ...listing import Episode
from ..theme import BORDER, MUTED


class EpisodeRow(QtWidgets.QFrame):
    """One matched episode displayed in the Watch view."""

    download_requested = QtCore.Signal(Episode)
    dismiss_requested = QtCore.Signal(Episode)

    def __init__(self, episode: Episode, parent=None) -> None:
        super().__init__(parent)
        self.episode = episode
        self.setObjectName("card")
        self.setStyleSheet(
            f"QFrame#card {{ background: #161A20; border: 1px solid {BORDER}; border-radius: 12px; }}"
        )

        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(12)

        # Thumbnail
        self._thumb = QtWidgets.QLabel()
        self._thumb.setFixedSize(64, 36)
        self._thumb.setScaledContents(True)
        self._thumb.setStyleSheet("background: #1D2229; border: 1px solid #2A3038; border-radius: 8px;")
        self._load_thumbnail(episode.thumbnail_url)
        layout.addWidget(self._thumb)

        # Info
        info = QtWidgets.QVBoxLayout()
        info.setSpacing(4)
        self._title = QtWidgets.QLabel(episode.title or "(sin título)")
        self._title.setStyleSheet("color: #E6E8EB; font-size: 14px; font-weight: 700;")
        self._title.setWordWrap(True)
        info.addWidget(self._title)

        meta = QtWidgets.QHBoxLayout()
        meta.setSpacing(12)
        self._date = QtWidgets.QLabel(episode.date or "—")
        self._date.setStyleSheet(f"color: {MUTED}; font-size: 12px;")
        self._guid_chip = QtWidgets.QLabel(episode.guid[:12] if episode.guid else "—")
        self._guid_chip.setStyleSheet(
            f"QLabel {{ background: #1D2229; border: 1px solid #2A3038; border-radius: 6px; "
            f"color: {MUTED}; font-size: 10px; padding: 2px 6px; }}"
        )
        meta.addWidget(self._date)
        meta.addWidget(self._guid_chip)
        meta.addStretch(1)
        info.addLayout(meta)

        self._snippet = QtWidgets.QLabel(episode.description[:120] if episode.description else "—")
        self._snippet.setStyleSheet(f"color: {MUTED}; font-size: 12px;")
        self._snippet.setWordWrap(True)
        info.addWidget(self._snippet)

        layout.addLayout(info, 1)

        # Actions
        actions = QtWidgets.QHBoxLayout()
        actions.setSpacing(8)
        self._download_btn = QtWidgets.QPushButton("Descargar")
        self._download_btn.setMinimumHeight(32)
        self._download_btn.setMinimumWidth(90)
        self._download_btn.clicked.connect(lambda: self.download_requested.emit(episode))
        actions.addWidget(self._download_btn)

        self._dismiss_btn = QtWidgets.QPushButton("Descartar")
        self._dismiss_btn.setObjectName("ghost")
        self._dismiss_btn.setMinimumHeight(32)
        self._dismiss_btn.setMinimumWidth(80)
        self._dismiss_btn.clicked.connect(lambda: self.dismiss_requested.emit(episode))
        actions.addWidget(self._dismiss_btn)
        layout.addLayout(actions)

    def _load_thumbnail(self, url: str | None) -> None:
        if not url:
            return
        # Thumbnails are loaded lazily in the view via a network manager to
        # avoid blocking; here we set a placeholder and let the caller update.
        self._thumb.setText("▲")
        self._thumb.setAlignment(QtCore.Qt.AlignCenter)
        self._thumb.setStyleSheet(
            "QLabel { background: #1D2229; border: 1px solid #2A3038; border-radius: 8px; "
            "color: #8B939E; font-size: 11px; }"
        )

    def set_thumbnail(self, pixmap: QtGui.QPixmap) -> None:
        self._thumb.setPixmap(pixmap.scaled(64, 36, QtCore.Qt.KeepAspectRatioByExpanding, QtCore.Qt.SmoothTransformation))
