"""Transiciones de la maquina de estados y publicacion."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

from allatu_grabber.config import Settings
from allatu_grabber.exceptions import GrabError
from allatu_grabber.grab import GrabJob


@pytest.fixture
def settings(cfg: Path) -> Settings:
    return Settings(output_dir=cfg / "out")


def test_host_invalido_falla_sin_red(settings: Settings) -> None:
    result = GrabJob("https://youtube.com/x", settings=settings).run()
    assert result.state == "failed"
    assert result.error is not None and result.error.code == "network"


def test_cancelado_antes_de_empezar(settings: Settings) -> None:
    cancel = threading.Event()
    cancel.set()
    result = GrabJob("https://www.mediasetinfinity.es/x", settings=settings, cancel=cancel).run()
    assert result.state == "cancelled"


def test_eventos_en_orden(settings: Settings) -> None:
    events: list[str] = []
    GrabJob(
        "https://youtube.com/x",
        settings=settings,
        on_event=lambda e: events.append(str(e.get("state"))),
    ).run()
    assert events[0] == "queued"
    assert events[1] == "resolving"
    assert events[-1] == "failed"


def test_un_solo_evento_terminal(settings: Settings) -> None:
    events: list[str] = []
    GrabJob(
        "https://youtube.com/x",
        settings=settings,
        on_event=lambda e: events.append(str(e.get("state"))),
    ).run()
    assert events.count("done") + events.count("failed") == 1


def test_no_deja_archivo_al_cancelar(settings: Settings, tmp_path: Path) -> None:
    cancel = threading.Event()
    cancel.set()
    GrabJob("https://www.mediasetinfinity.es/x", settings=settings, cancel=cancel).run()
    assert not (settings.output_dir / "x.mp4").exists()


def test_codigo_de_error_invalido_revienta() -> None:
    with pytest.raises(ValueError):
        GrabError("inventado", "msg", "fix")


def test_nombre_sale_de_la_plantilla(settings: Settings) -> None:
    from allatu_grabber.listing import Episode

    job = GrabJob("https://www.mediasetinfinity.es/x", settings=settings)
    job._episode = Episode("40_1", "2026-12-01", "¡Allá tú! Marc", "", None, "")
    assert job._build_filename() == "AllaTu_2026-12-01_alla_tu_marc.mp4"
