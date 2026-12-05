"""Fixtures compartidas para el suite de pruebas de allatu_grabber.

Todas las rutas de configuracion/estado se redirigen a un directorio temporal
para no tocar el %LOCALAPPDATA% real del equipo.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import allatu_grabber.config as config_module
import allatu_grabber.state as state_module


@pytest.fixture
def tmp_config(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Redirige el directorio de configuracion a tmp_path y lo devuelve."""
    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(config_module, "config_dir", lambda: cfg_dir)
    # state/cookies/wvd derivan de config_dir, por lo tanto apuntan a tmp.
    return cfg_dir


@pytest.fixture
def config_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Redirige config_path a un archivo JSON temporal y lo devuelve."""
    p = tmp_path / "config.json"
    monkeypatch.setattr(config_module, "config_path", lambda: p)
    return p


@pytest.fixture
def state_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Redirige state_path a un archivo JSON temporal y lo devuelve."""
    p = tmp_path / "state.json"
    monkeypatch.setattr(config_module, "state_path", lambda: p)
    monkeypatch.setattr(state_module, "state_path", lambda: p)
    return p


class FakeResponse:
    """Respuesta HTTP falsa para evitar llamadas de red reales."""

    def __init__(self, text: str, status_code: int = 200) -> None:
        self.text = text
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            from httpx import HTTPStatusError

            raise HTTPStatusError("error", request=None, response=self)  # type: ignore[arg-type]


class FakeClient:
    """Cliente HTTP falso que devuelve un HTML estatico (sin red real)."""

    def __init__(self, html: str) -> None:
        self.html = html

    def get(self, url: str, **kwargs: object) -> FakeResponse:
        return FakeResponse(self.html)


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
