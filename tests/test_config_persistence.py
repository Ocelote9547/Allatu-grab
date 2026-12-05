"""Tests for persisted application settings."""

from __future__ import annotations

from pathlib import Path

from allatu_grabber.config import Settings


def test_settings_round_trip_persists_paths_and_values(tmp_config: Path) -> None:
    settings = Settings.load()
    settings.output_dir = tmp_config / "episodes"
    settings.cookies_path = tmp_config / "cookies.txt"
    settings.retention_days = 14
    settings.poll_interval_seconds = 180
    settings.auto_download = True
    settings.save()

    restored = Settings.load()

    assert restored.output_dir == tmp_config / "episodes"
    assert restored.cookies_path == tmp_config / "cookies.txt"
    assert restored.retention_days == 14
    assert restored.poll_interval_seconds == 180
    assert restored.auto_download is True


def test_settings_load_uses_defaults_when_config_is_missing(tmp_config: Path) -> None:
    settings = Settings.load()

    assert settings.output_dir == tmp_config / "downloads"
    assert settings.poll_interval_seconds == 300
    assert settings.active_hours_start == 8
    assert settings.active_hours_end == 23
    assert settings.auto_download is False
