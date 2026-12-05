"""Precedencia de configuracion: kwargs > entorno > config.json > defecto."""

from __future__ import annotations

from pathlib import Path

import pytest

from allatu_grabber.config import Settings


@pytest.fixture(autouse=True)
def _json(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    path = tmp_path / "config.json"
    monkeypatch.setattr("allatu_grabber.config.config_path", lambda: path)
    return path


def test_defecto(_json: Path) -> None:
    assert Settings.load().keyword == "Marc"


def test_json_sobreescribe_defecto(_json: Path) -> None:
    _json.write_text('{"keyword": "Ana"}', encoding="utf-8")
    assert Settings.load().keyword == "Ana"


def test_entorno_sobreescribe_json(_json: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _json.write_text('{"keyword": "Ana"}', encoding="utf-8")
    monkeypatch.setenv("ALLATU_KEYWORD", "Luis")
    assert Settings.load().keyword == "Luis"


def test_kwargs_sobreescriben_entorno(_json: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALLATU_KEYWORD", "Luis")
    assert Settings(keyword="Eva").keyword == "Eva"


def test_plantilla_sin_slug_falla() -> None:
    with pytest.raises(ValueError):
        Settings(output_template="AllaTu_{date}")


def test_locations_vacias_fallan() -> None:
    with pytest.raises(ValueError):
        Settings(locations=["  "])
