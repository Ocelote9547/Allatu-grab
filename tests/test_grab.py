"""Pruebas de grab.py: saneo, validación de host y máquina de estados."""
# isort: skip_file

from __future__ import annotations

import tempfile

import pytest
from allatu_grabber.grab import (
    AllatuGrabError,
    CLASS_CANCELLED,
    CLASS_MANIFEST_CHANGE,
    GrabResult,
    _sanitize_ntfs,
    grab,
)


def test_sanitize_ntfs_removes_forbidden_chars() -> None:
    assert _sanitize_ntfs('AllaTu <weird>:name|.mp4') == "AllaTu _weird__name_.mp4"
    assert _sanitize_ntfs("CON") == "_CON"
    assert _sanitize_ntfs("   ") == "episodio"
    assert _sanitize_ntfs("AllaTu_04-12-2026_slug") == "AllaTu_04-12-2026_slug"


def test_grab_rejects_unsupported_host() -> None:
    with tempfile.TemporaryDirectory() as td:
        result = grab("https://otro-sitio.com/video", td)
    assert isinstance(result, GrabResult)
    assert result.ok is False
    assert result.error is not None
    assert result.error.code == CLASS_MANIFEST_CHANGE
    assert "Host no soportado" in result.error.user_message_es


def test_grab_never_raises_returns_result() -> None:
    with tempfile.TemporaryDirectory() as td:
        result = grab("https://www.mediasetinfinity.es/inexistente", td)
    assert isinstance(result, GrabResult)
    # No debe lanzar excepción aunque falle la descarga.


def test_check_cancel_raises_cancelled() -> None:
    import threading

    from allatu_grabber.grab import _check_cancel

    ev = threading.Event()
    _check_cancel(ev)  # no cancelado: no lanza
    ev.set()
    with pytest.raises(AllatuGrabError) as excinfo:
        _check_cancel(ev)
    assert excinfo.value.code == CLASS_CANCELLED
