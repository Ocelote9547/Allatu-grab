"""Fixtures compartidas para el suite de pruebas de allatu-grabber."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def feed_page_1() -> dict:
    """Contenido del fixture del listado (página 1, 3 episodios)."""
    with open(FIXTURES_DIR / "feed_page_1.json", encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture
def tmp_state_path(tmp_path: Path) -> Path:
    """Ruta temporal para state.json."""
    return tmp_path / "state.json"


@pytest.fixture
def tmp_config_dir(tmp_path: Path) -> Path:
    """Directorio temporal de configuración."""
    return tmp_path / "config"
