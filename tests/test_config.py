"""Pruebas de config.py: valores por defecto y precedencia."""

from __future__ import annotations

import json
from pathlib import Path

from allatu_grabber.config import AppSettings


def test_defaults() -> None:
    s = AppSettings()
    assert s.keyword == "Marc"
    assert s.location == "Lleida"
    assert s.poll_interval == 300
    assert s.auto_download is False
    assert s.min_free_space_gb == 2.0


def test_config_json_overrides_defaults(tmp_path: Path, monkeypatch) -> None:
    config_dir = tmp_path / "cfg"
    config_dir.mkdir()
    (config_dir / "config.json").write_text(
        json.dumps({"poll_interval": 120, "auto_download": True, "keyword": "Ana"}),
        encoding="utf-8",
    )
    monkeypatch.setenv("ALLATU_CONFIG_DIR", str(config_dir))
    monkeypatch.delenv("ALLATU_POLL_INTERVAL", raising=False)
    monkeypatch.delenv("ALLATU_KEYWORD", raising=False)

    s = AppSettings()
    assert s.poll_interval == 120
    assert s.auto_download is True
    assert s.keyword == "Ana"


def test_env_var_overrides_config_json(tmp_path: Path, monkeypatch) -> None:
    config_dir = tmp_path / "cfg"
    config_dir.mkdir()
    (config_dir / "config.json").write_text(
        json.dumps({"poll_interval": 120}), encoding="utf-8"
    )
    monkeypatch.setenv("ALLATU_CONFIG_DIR", str(config_dir))
    monkeypatch.setenv("ALLATU_POLL_INTERVAL", "60")

    s = AppSettings()
    assert s.poll_interval == 60


def test_save_config_roundtrip(tmp_path: Path, monkeypatch) -> None:
    config_dir = tmp_path / "cfg"
    config_dir.mkdir()
    monkeypatch.setenv("ALLATU_CONFIG_DIR", str(config_dir))

    s = AppSettings()
    s.output_dir = tmp_path / "out"
    s.save_config()

    data = json.loads((config_dir / "config.json").read_text(encoding="utf-8"))
    assert data["output_dir"] == str(tmp_path / "out")


def test_config_dir_fallback() -> None:
    s = AppSettings()
    assert s.config_dir().name == "allatu-grabber"
    assert s.state_path().name == "state.json"
    assert s.config_path().name == "config.json"
