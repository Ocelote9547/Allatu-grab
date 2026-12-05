"""In-app toast notifications (bottom-right, auto-dismiss)."""

from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets

from ..theme import BORDER, MUTED, SURFACE, TEXT, TOAST_DISMISS_MS


class ToastWidget(QtWidgets.QFrame):
    """A single toast notification."""

    def __init__(
        self,
        title: str,
        message: str = "",
        parent=None,
        dismiss_ms: int = TOAST_DISMISS_MS,
    ) -> None:
        super().__init__(parent, QtCore.Qt.FramelessWindowHint | QtCore.Qt.Tool)
        self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
        self.setObjectName("toast")

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(4)

        title_label = QtWidgets.QLabel(title)
        title_label.setStyleSheet(f"color: {TEXT}; font-size: 13px; font-weight: 700;")
        layout.addWidget(title_label)

        if message:
            msg_label = QtWidgets.QLabel(message)
            msg_label.setStyleSheet(f"color: {MUTED}; font-size: 12px;")
            msg_label.setWordWrap(True)
            layout.addWidget(msg_label)

        self.setStyleSheet(
            f"QFrame#toast {{"
            f"background: {SURFACE};"
            f"border: 1px solid {BORDER};"
            f"border-radius: 12px;"
            f"}}"
        )

        self._dismiss_timer = QtCore.QTimer(self)
        self._dismiss_timer.setSingleShot(True)
        self._dismiss_timer.timeout.connect(self.dismiss)
        self._dismiss_timer.start(dismiss_ms)

        # Fade in
        self._opacity = QtWidgets.QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._opacity)
        self._anim = QtCore.QPropertyAnimation(self._opacity, b"opacity", self)
        self._anim.setDuration(180)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()

    def dismiss(self) -> None:
        self._anim.stop()
        self._anim.setDirection(QtCore.QAbstractAnimation.Backward)
        self._anim.setDuration(220)
        self._anim.finished.connect(self.close)
        self._anim.start()

    def showEvent(self, event: QtGui.QShowEvent) -> None:  # noqa: D401
        super().showEvent(event)


class ToastManager:
    """Manages a stack of toasts anchored to a parent widget."""

    def __init__(self, parent: QtWidgets.QWidget) -> None:
        self._parent = parent
        self._toasts: list[ToastWidget] = []

    def show(self, title: str, message: str = "", dismiss_ms: int = TOAST_DISMISS_MS) -> None:
        toast = ToastWidget(title, message, self._parent, dismiss_ms)
        self._toasts.append(toast)
        toast.destroyed.connect(lambda: self._toasts.remove(toast))
        self._reposition()
        toast.show()

    def _reposition(self) -> None:
        """Stack toasts bottom-right of the parent."""
        if not self._parent.isVisible():
            return
        parent_rect = self._parent.geometry()
        gap = 16
        width = 340
        y = parent_rect.bottom() - gap
        for toast in self._toasts:
            toast.adjustSize()
            h = toast.height()
            x = parent_rect.right() - width - gap
            toast.setGeometry(x, y - h, width, h)
            y -= h + gap

    def dismiss_all(self) -> None:
        for toast in list(self._toasts):
            toast.dismiss()
