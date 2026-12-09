"""Configuracion de la aplicacion.

Lee ``config.json`` desde el directorio de configuracion (``%LOCALAPPDATA%\\
allatu-grabber`` en Windows, ``~/.config/allatu-grabber`` en Linux, o la
variable de entorno ``ALLATU_CONFIG_DIR``) usando pydantic-settings.

Todos los campos son opcionales con valores por defecto razonables para que
el paquete se importe y se pueda instanciar sin archivo de configuracion.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource


def _default_config_dir() -> Path:
    """Directorio de configuracion segun plataforma."""
    if os.name == "nt":
        appdata = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(appdata) / "allatu-grabber"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "allatu-grabber"


class ConfigFileSource(PydanticBaseSettingsSource):
    """Fuente de settings que lee un archivo JSON plano."""

    def __init__(self, settings_cls: type[BaseSettings]) -> None:
        super().__init__(settings_cls)
        env_file = os.environ.get("ALLATU_CONFIG_FILE", "").strip()
        config_dir = Path(os.environ.get("ALLATU_CONFIG_DIR", _default_config_dir()))
        self.config_path = Path(env_file) if env_file else (
            config_dir / "config.json"
        )
        self._data: dict[str, Any] = {}
        self._load()

    def _load(self) -> None:
        try:
            with open(self.config_path, encoding="utf-8") as fh:
                self._data = json.load(fh) or {}
        except FileNotFoundError:
            self._data = {}
        except (json.JSONDecodeError, OSError) as exc:  # pragma: no cover - defensive
            raise RuntimeError(f"No se pudo leer {self.config_path}: {exc}") from exc

    def get_field_value(self, field: Any, field_name: str) -> tuple[Any, str, bool]:
        if field_name in self._data:
            return self._data[field_name], field_name, False
        return None, field_name, True

    def __call__(self) -> dict[str, Any]:  # pragma: no cover - pydantic interface
        return dict(self._data)


class AppSettings(BaseSettings):
    """Ajustes del grabador.

    Se priorizan: variables de entorno > config.json > valores por defecto.
    """

    # ---- rutas ----
    output_dir: Path = Field(
        default=Path(os.environ.get("ALLATU_OUTPUT_DIR", Path.home() / "Downloads" / "allatu")),
        description="Carpeta de episodios descargados (MP4).",
    )
    cookies_path: Path | None = Field(
        default=None,
        description="Ruta a una cookies.txt (formato Netscape) de mediasetinfinity.es.",
    )
    wvd_path: Path | None = Field(
        default=None,
        description="Ruta al dispositivo Widevine .wvd.",
    )

    # ---- match ----
    keyword: str = Field(default="Marc", description="Nombre del concursante (match en descripcion).")
    location: str = Field(
        default="Lleida",
        description="Localidad del concursante (se acepta Lérida).",
    )

    # ---- watcher ----
    poll_interval: int = Field(default=300, ge=30, description="Segundos entre polls del listado.")
    active_hours_start: int = Field(default=8, ge=0, le=23, description="Hora de inicio del horario activo.")
    active_hours_end: int = Field(default=22, ge=0, le=23, description="Hora de fin del horario activo.")
    auto_download: bool = Field(default=False, description="Descargar automaticamente al hacer match.")
    retention_days: int = Field(default=30, ge=0, description="Dias de retencion de episodios (0 = sin borrar).")

    # ---- grab ----
    request_timeout: float = Field(default=30.0, description="Timeout de peticiones HTTP (segundos).")
    max_retries: int = Field(default=3, ge=0, description="Reintentos con backoff exponencial (red/licencia).")
    min_free_space_gb: float = Field(
        default=2.0, ge=0.0, description="Espacio libre mínimo en GB para iniciar un grab."
    )

    model_config = {
        "env_prefix": "ALLATU_",
        "env_file": None,
        "case_sensitive": False,
    }

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Prioridad: variables de entorno > config.json > valores por defecto.
        # En pydantic-settings v2, las fuentes anteriores en la tupla prevalecen
        # sobre las posteriores, por tanto env_settings va antes de ConfigFileSource.
        return init_settings, env_settings, ConfigFileSource(settings_cls)

    def config_dir(self) -> Path:
        """Directorio donde vive config.json y state.json."""
        return Path(os.environ.get("ALLATU_CONFIG_DIR", _default_config_dir()))

    def state_path(self) -> Path:
        return self.config_dir() / "state.json"

    def config_path(self) -> Path:
        return self.config_dir() / "config.json"

    def save_config(self) -> None:
        """Persiste los ajustes actuales en config.json."""
        path = self.config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {k: (str(v) if isinstance(v, Path) else v) for k, v in self.model_dump().items()}
        tmp = path.with_suffix(".json.tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
        tmp.replace(path)
