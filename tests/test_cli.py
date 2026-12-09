"""Pruebas de cli.py: --help, preflight, state reset."""

from __future__ import annotations

import pytest

from allatu_grabber.cli import main


def test_help_works() -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["--help"])
    assert excinfo.value.code == 0


def test_preflight_returns_nonzero_without_binaries() -> None:
    # Sin ffmpeg/ffprobe/mp4decrypt en PATH (entorno de pruebas), preflight falla.
    code = main(["preflight"])
    assert code != 0


def test_state_reset() -> None:
    assert main(["state", "reset"]) == 0
