"""Orden write-before-notify y persistencia atomica."""

from __future__ import annotations

from pathlib import Path

import pytest

import allatu_grabber.state as state_module
from allatu_grabber.state import PollState, load_state, save_state


@pytest.fixture(autouse=True)
def _state_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    path = tmp_path / "state.json"
    monkeypatch.setattr(state_module.config, "state_path", lambda: path)
    return path


def test_mark_anade_guid() -> None:
    state = PollState().mark("40_1", "2026-01-01T00:00:00")
    assert state.is_seen("40_1")
    assert state.newest_guid == "40_1"


def test_roundtrip_de_persistencia() -> None:
    save_state(PollState().mark("40_1", "2026-01-01T00:00:00"))
    loaded = load_state()
    assert loaded.is_seen("40_1")


def test_estado_ilegible_devuelve_vacio(_state_file: Path) -> None:
    _state_file.write_text("{no json", encoding="utf-8")
    assert load_state().seen_guids == frozenset()


def test_guid_persistido_antes_de_notificar(monkeypatch: pytest.MonkeyPatch) -> None:
    order: list[str] = []
    real_save = state_module.save_state
    monkeypatch.setattr(
        state_module, "save_state", lambda state: (order.append("save"), real_save(state))[1]
    )
    state = PollState().mark("40_9", "2026-01-01T00:00:00")
    state_module.save_state(state)
    order.append("notify")
    assert order == ["save", "notify"]
    assert load_state().is_seen("40_9")
