"""Pruebas de state.py: persistencia atómica y write-before-notify."""

from __future__ import annotations

import json
from pathlib import Path

from allatu_grabber.state import State


def test_mark_seen_new_then_dup(tmp_path: Path) -> None:
    p = tmp_path / "state.json"
    state = State(p).load()
    assert state.mark_seen("GUID-1") is True
    assert state.mark_seen("GUID-1") is False  # duplicado: no se notifica dos veces
    assert "GUID-1" in state.seen


def test_state_persists_across_reload(tmp_path: Path) -> None:
    p = tmp_path / "state.json"
    state = State(p).load()
    state.mark_seen("GUID-A")
    state.set_newest("GUID-A")

    # Recarga desde disco: el GUID debe seguir ahí (write-before-notify).
    reloaded = State(p).load()
    assert "GUID-A" in reloaded.seen
    assert reloaded.newest_guid == "GUID-A"
    assert reloaded.last_poll is not None


def test_state_file_is_atomic_json(tmp_path: Path) -> None:
    p = tmp_path / "state.json"
    state = State(p).load()
    state.mark_seen("GUID-X")
    raw = p.read_text(encoding="utf-8")
    data = json.loads(raw)
    assert data["seen"] == ["GUID-X"]
    assert data["newest_guid"] == "GUID-X"
    # No debe quedar fichero .tmp suelto.
    assert not (tmp_path / "state.json.tmp").exists()


def test_reset_clears_memory_and_disk(tmp_path: Path) -> None:
    p = tmp_path / "state.json"
    state = State(p).load()
    state.mark_seen("GUID-Z")
    assert p.exists()
    state.reset()
    assert state.seen == set()
    assert state.newest_guid is None
    assert not p.exists()


def test_load_missing_or_corrupt_does_not_raise(tmp_path: Path) -> None:
    p = tmp_path / "state.json"
    # Fichero ausente.
    state = State(p).load()
    assert state.seen == set()
    # Fichero corrupto.
    p.write_text("{ no es json ", encoding="utf-8")
    state2 = State(p).load()
    assert state2.seen == set()
