"""Reusable styled widgets for the allatu-grabber UI."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .theme import icon


class Chip(QLabel):
    """Small severity chip (success / warning / error / muted)."""

    def __init__(self, text: str, severity: str = "muted", parent=None) -> None:
        super().__init__(text, parent)
        self.setObjectName("Chip")
        self.setProperty("severity", severity)
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor if severity != "muted" else Qt.ArrowCursor)


class StatusBar(QFrame):
    """Inline status chip row (one message + optional fix hint)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Surface")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(10)

        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(16, 16)
        self.icon_lbl.setScaledContents(True)

        self.msg_lbl = QLabel()
        self.msg_lbl.setObjectName("Hint")
        self.msg_lbl.setWordWrap(True)

        self.fix_lbl = QLabel()
        self.fix_lbl.setObjectName("Muted")
        self.fix_lbl.setWordWrap(True)
        self.fix_lbl.hide()

        lay.addWidget(self.icon_lbl)
        lay.addWidget(self.msg_lbl, 1)
        lay.addWidget(self.fix_lbl)
        self.hide()

    def show_status(
        self,
        kind: str,
        message: str,
        fix: str | None = None,
    ) -> None:
        """kind: success | warning | error | info | muted"""
        self.icon_lbl.setPixmap(icon(kind).pixmap(16, 16))
        self.msg_lbl.setText(message)
        self.fix_lbl.setText(fix or "")
        self.fix_lbl.setVisible(bool(fix))
        self.setProperty("severity", kind)
        self.style().unpolish(self)
        self.style().polish(self)
        self.show()

    def clear(self) -> None:
        self.hide()


class PrimaryButton(QPushButton):
    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(text, parent)
        self.setObjectName("Primary")


class SecondaryButton(QPushButton):
    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(text, parent)
        self.setObjectName("Secondary")


class DangerButton(QPushButton):
    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(text, parent)
        self.setObjectName("Danger")


class SuccessButton(QPushButton):
    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(text, parent)
        self.setObjectName("Success")


class IconButton(QToolButton):
    def __init__(self, icon_name: str, tooltip: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("IconButton")
        self.setIcon(icon(icon_name))
        self.setToolTip(tooltip)


class EmptyState(QWidget):
    """Empty-state card: icon + title + one line of text + optional action."""

    def __init__(
        self,
        icon_name: str,
        title: str,
        text: str,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("EmptyState")
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(14)

        self.icon_lbl = QLabel()
        self.icon_lbl.setPixmap(icon(icon_name).pixmap(64, 64))
        self.icon_lbl.setScaledContents(True)
        self.icon_lbl.setFixedSize(64, 64)
        self.icon_lbl.setAlignment(Qt.AlignCenter)

        self.title_lbl = QLabel(title)
        self.title_lbl.setObjectName("EmptyTitle")
        self.title_lbl.setAlignment(Qt.AlignCenter)

        self.text_lbl = QLabel(text)
        self.text_lbl.setObjectName("EmptyText")
        self.text_lbl.setAlignment(Qt.AlignCenter)
        self.text_lbl.setWordWrap(True)

        lay.addWidget(self.icon_lbl)
        lay.addWidget(self.title_lbl)
        lay.addWidget(self.text_lbl)


class Toast(QFrame):
    """Single bottom-right toast that auto-dismisses."""

    def __init__(
        self,
        severity: str,
        title: str,
        message: str,
        duration_ms: int = 5000,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setProperty("sev", severity)
        self.setFixedWidth(360)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(12)

        self.icon_lbl = QLabel()
        self.icon_lbl.setPixmap(icon(severity).pixmap(20, 20))
        self.icon_lbl.setScaledContents(True)
        self.icon_lbl.setFixedSize(20, 20)

        col = QVBoxLayout()
        col.setSpacing(2)
        self.title_lbl = QLabel(title)
        self.title_lbl.setObjectName("ToastTitle")
        self.msg_lbl = QLabel(message)
        self.msg_lbl.setObjectName("ToastMessage")
        self.msg_lbl.setWordWrap(True)
        col.addWidget(self.title_lbl)
        col.addWidget(self.msg_lbl)

        lay.addWidget(self.icon_lbl)
        lay.addLayout(col, 1)

        self._anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._anim.setDuration(300)
        self._anim.setEasingCurve(QEasingCurve.InOutQuad)

        self._timer = None
        self._duration_ms = duration_ms

    def showEvent(self, event) -> None:  # noqa: N802 - nombre impuesto por Qt
        super().showEvent(event)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()
        if self._duration_ms > 0:
            from PySide6.QtCore import QTimer

            self._timer = QTimer(self)
            self._timer.setSingleShot(True)
            self._timer.timeout.connect(self.dismiss)
            self._timer.start(self._duration_ms)

    def dismiss(self) -> None:
        if self._timer:
            self._timer.stop()
            self._timer = None
        self._anim.setStartValue(1.0)
        self._anim.setEndValue(0.0)
        self._anim.finished.connect(self._do_close)
        self._anim.start()

    def _do_close(self) -> None:
        self.hide()
        self.deleteLater()


class ToastManager:
    """Stacks toasts bottom-right of a parent widget."""

    def __init__(self, parent) -> None:
        self.parent = parent
        self.toasts = []

    def show(
        self,
        severity: str,
        title: str,
        message: str,
        duration_ms: int = 5000,
    ) -> None:
        toast = Toast(severity, title, message, duration_ms, self.parent)
        self.toasts.append(toast)
        self._restack()
        toast.show()
        toast.destroyed.connect(lambda: self._remove(toast))

    def _restack(self) -> None:
        try:
            y = self.parent.height() - 20
        except RuntimeError:  # parent ya fue destruido
            return
        for toast in reversed(self.toasts):
            y -= toast.height() + 12
            try:
                toast.move(self.parent.width() - toast.width() - 20, max(y, 20))
                toast.raise_()
            except RuntimeError:
                continue

    def _remove(self, toast) -> None:
        if toast in self.toasts:
            self.toasts.remove(toast)
        try:
            self._restack()
        except RuntimeError:
            pass
