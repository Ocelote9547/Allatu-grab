"""Persistencia atómica del estado de sondeo (state.json en el directorio de configuración).

Semántica write-before-notify: un GUID se persiste antes de que se emita el
evento de coincidencia, por lo que un reinicio nunca re-notifica un episodio
ya visto.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from .config import state_path


@dataclass(frozen=True)
class PollState:
    seen_guids: frozenset[str] = field(default_factory=frozenset)
    newest_guid: str | None = None
    last_poll_timestamp: str | None = None

    def is_seen(self, guid: str) -> bool:
        return guid in self.seen_guids

    def mark(self, guid: str, timestamp: str) -> "PollState":
        return PollState(
            seen_guids=frozenset(set(self.seen_guids) | {guid}),
            newest_guid=guid,
            last_poll_timestamp=timestamp,
        )


def load_state() -> PollState:
    path = state_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return PollState()
    if not isinstance(data, dict):
        return PollState()
    seen = data.get("seen_guids")
    if not isinstance(seen, list):
        seen = []
    return PollState(
        seen_guids=frozenset(str(x) for x in seen),
        newest_guid=data.get("newest_guid"),
        last_poll_timestamp=data.get("last_poll_timestamp"),
    )


def save_state(state: PollState) -> None:
    path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "seen_guids": sorted(state.seen_guids),
        "newest_guid": state.newest_guid,
        "last_poll_timestamp": state.last_poll_timestamp,
    }
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
