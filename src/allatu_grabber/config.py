"""Configuración de la aplicación cargada desde config.json en %LOCALAPPDATA%\\allatu-grabber."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Final

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource

from .mediaset import PROGRAM_URL

APP_NAME: Final = "allatu-grabber"
CONFIG_FILE_NAME: Final = "config.json"
STATE_FILE_NAME: Final = "state.json"


def config_dir() -> Path:
    """Directorio de configuración por usuario (%LOCALAPPDATA%\\allatu-grabber)."""
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / APP_NAME


def config_path() -> Path:
    return config_dir() / CONFIG_FILE_NAME


def state_path() -> Path:
    return config_dir() / STATE_FILE_NAME


def cookies_path() -> Path:
    return config_dir() / "cookies.txt"


def wvd_path() -> Path:
    return config_dir() / "device.wvd"


class _JsonConfigSource(PydanticBaseSettingsSource):
    """Fuente de configuración que lee config.json sin fallar si falta."""

    def __init__(self, settings_cls: type[BaseSettings]) -> None:
        super().__init__(settings_cls)
        self._path = config_path()

    def __call__(self) -> dict[str, Any]:
        try:
            with self._path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, json.JSONDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    def get_field_value(self, field: Any, field_name: str) -> tuple[Any, str, bool]:
        data = self()
        return data.get(field_name), field_name, field_name in data


class Settings(BaseSettings):
    output_dir: Path = Field(default=config_dir() / "downloads")
    cookies_path: Path = Field(default=config_dir() / "cookies.txt")
    wvd_path: Path = Field(default=config_dir() / "device.wvd")
    program_url: str = Field(default=PROGRAM_URL)
    keyword: str = Field(default="Marc", min_length=1)
    locations: list[str] = Field(default=["Lleida", "Lérida"])
    poll_interval_seconds: int = Field(default=300, gt=0)
    active_hours_start: int = Field(default=8, ge=0, le=23)
    active_hours_end: int = Field(default=23, ge=0, le=23)
    auto_download: bool = Field(default=False)
    retention_days: int = Field(default=30, ge=0)

    @classmethod
    def settings_customise_sources(  # type: ignore[override]
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: tuple[PydanticBaseSettingsSource, ...],
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (_JsonConfigSource(settings_cls),)

    @field_validator("locations")
    @classmethod
    def _clean_locations(cls, values: list[str]) -> list[str]:
        cleaned = [str(v).strip() for v in values if str(v).strip()]
        if not cleaned:
            raise ValueError("locations debe contener al menos un valor")
        return cleaned

    @model_validator(mode="after")
    def _make_paths_absolute(self) -> "Settings":
        for name in ("output_dir", "cookies_path", "wvd_path"):
            value = getattr(self, name)
            if isinstance(value, Path) and not value.is_absolute():
                setattr(self, name, config_dir() / value)
        return self

    def save(self) -> None:
        directory = config_dir()
        directory.mkdir(parents=True, exist_ok=True)
        target = config_path()
        tmp = target.with_name(target.name + ".tmp")
        payload = {
            key: (str(value) if isinstance(value, Path) else value)
            for key, value in self.model_dump().items()
        }
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, target)

    @classmethod
    def load(cls) -> "Settings":
        return cls()
