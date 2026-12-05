"""Configuracion desde config.json, entorno (ALLATU_*) y argumentos.

Precedencia: argumentos > variables de entorno > config.json > valores por
defecto.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Final

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

from .mediaset import PROGRAM_URL

APP_NAME: Final = "allatu-grabber"
CONFIG_FILE_NAME: Final = "config.json"
STATE_FILE_NAME: Final = "state.json"
DEFAULT_TEMPLATE: Final = "AllaTu_{date}_{slug}"
MIN_FREE_BYTES: Final = 2 * 1024**3  # 2 GiB


def config_dir() -> Path:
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
    """Lee config.json una sola vez; tolera ausencia y JSON invalido."""

    def __init__(self, settings_cls: type[BaseSettings]) -> None:
        super().__init__(settings_cls)
        self._path = config_path()
        self._cache: dict[str, Any] | None = None

    def _data(self) -> dict[str, Any]:
        if self._cache is None:
            try:
                parsed = json.loads(self._path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                parsed = {}
            self._cache = parsed if isinstance(parsed, dict) else {}
        return self._cache

    def __call__(self) -> dict[str, Any]:
        return dict(self._data())

    def get_field_value(self, field: Any, field_name: str) -> tuple[Any, str, bool]:
        data = self._data()
        return data.get(field_name), field_name, field_name in data


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ALLATU_", extra="ignore")

    output_dir: Path = Field(default_factory=lambda: config_dir() / "downloads")
    cookies_path: Path = Field(default_factory=cookies_path)
    wvd_path: Path = Field(default_factory=wvd_path)
    program_url: str = Field(default=PROGRAM_URL)
    keyword: str = Field(default="Marc", min_length=1)
    locations: list[str] = Field(default_factory=lambda: ["Lleida", "Lérida"])
    output_template: str = Field(default=DEFAULT_TEMPLATE)
    poll_interval_seconds: int = Field(default=300, gt=0)
    active_hours_start: int = Field(default=8, ge=0, le=23)
    active_hours_end: int = Field(default=23, ge=0, le=23)
    auto_download: bool = Field(default=False)
    notify_only: bool = Field(default=True)
    retention_days: int = Field(default=30, ge=0)
    webhook_url: str = Field(default="")
    start_minimized_to_tray: bool = Field(default=False)
    default_quality: str = Field(default="best")

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: tuple[PydanticBaseSettingsSource, ...],
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (init_settings, env_settings, _JsonConfigSource(settings_cls))

    @field_validator("locations")
    @classmethod
    def _clean_locations(cls, values: list[str]) -> list[str]:
        cleaned = [str(v).strip() for v in values if str(v).strip()]
        if not cleaned:
            raise ValueError("locations debe contener al menos un valor")
        return cleaned

    @field_validator("output_template")
    @classmethod
    def _check_template(cls, value: str) -> str:
        if "{slug}" not in value:
            raise ValueError("output_template debe contener {slug}")
        return value

    @model_validator(mode="after")
    def _make_paths_absolute(self) -> Settings:
        for name in ("output_dir", "cookies_path", "wvd_path"):
            value = getattr(self, name)
            if not value.is_absolute():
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
    def load(cls) -> Settings:
        return cls()
