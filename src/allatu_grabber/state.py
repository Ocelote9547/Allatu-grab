"""Estado persistente del grabador.

Lectura/escritura atomica de ``state.json``:

- ``seen`` : conjunto de GUIDs de episodios ya vistos/notificados.
- ``newest_guid`` : GUID del episodio mas nuevo visto hasta ahora.
- ``last_poll`` : timestamp ISO-8601 del ultimo poll.

Semantica *write-before-notify*: un GUID se anade a ``seen`` y se persiste
*antes* de emitir la notificacion/descarga, de modo que un reinicio nunca
re-notifica un episodio ya procesado.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any


class State:
    """Estado en memoria con persistencia atomica en disco."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.seen: set[str] = set()
        self.newest_guid: str | None = None
        self.last_poll: str | None = None
        self._loaded = False

    # ------------------------------------------------------------------ load
    def load(self) -> "State":
        """Carga el estado desde disco (no falla si falta o esta corrupto)."""
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh) or {}
        except FileNotFoundError:
            data = {}
        except (json.JSONDecodeError, OSError):
            data = {}

        seen = data.get("seen", [])
        if isinstance(seen, list):
            self.seen = {str(x) for x in seen}
        else:
            self.seen = set()
        self.newest_guid = data.get("newest_guid")
        self.last_poll = data.get("last_poll")
        self._loaded = True
        return self

    # ------------------------------------------------------------------ save
    def save(self) -> None:
        """Escribe el estado de forma atomica (write tmp + replace)."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload: dict[str, Any] = {
            "seen": sorted(self.seen),
            "newest_guid": self.newest_guid,
            "last_poll": self.last_poll,
        }
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        os.replace(tmp, self.path)

    # ------------------------------------------------------------------ mark
    def mark_seen(self, guid: str) -> bool:
        """Marca un GUID como visto y persiste.

        Devuelve ``True`` si el GUID era nuevo (no estaba en ``seen``),
        ``False`` si ya estaba visto.
        """
        if guid in self.seen:
            return False
        self.seen.add(guid)
        if self.newest_guid is None:
            self.newest_guid = guid
        self.last_poll = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        self.save()
        return True

    def set_newest(self, guid: str) -> None:
        """Actualiza el GUID mas conocido y persiste."""
        if self.newest_guid != guid:
            self.newest_guid = guid
        self.last_poll = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        self.save()

    def reset(self) -> None:
        """Borra el estado y el archivo de disco."""
        self.seen = set()
        self.newest_guid = None
        self.last_poll = None
        try:
            self.path.unlink(missing_ok=True)  # type: ignore[attr-defined]
        except TypeError:  # pragma: no cover - Python < 3.8 compat
            if self.path.exists():
                self.path.unlink()
