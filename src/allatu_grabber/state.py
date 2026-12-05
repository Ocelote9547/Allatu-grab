"""Persistencia atomica del estado de sondeo.

Semantica write-before-notify: el GUID se persiste antes de emitir la
coincidencia, de modo que un reinicio nunca re-notifica un episodio visto.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from . import config


@dataclass(frozen=True)
class PollState:
    seen_guids: frozenset[str] = field(default_factory=frozenset)
    newest_guid: str | None = None
    last_poll_timestamp: str | None = None

    def is_seen(self, guid: str) -> bool:
        return guid in self.seen_guids

    def mark(self, guid: str, timestamp: str) -> PollState:
        return PollState(
            seen_guids=frozenset(self.seen_guids | {guid}),
            newest_guid=guid,
            last_poll_timestamp=timestamp,
        )


def load_state() -> PollState:
    try:
        data = json.loads(config.state_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return PollState()
    if not isinstance(data, dict):
        return PollState()
    seen = data.get("seen_guids")
    if not isinstance(seen, list):
        seen = []
    return PollState(
        seen_guids=frozenset(str(item) for item in seen),
        newest_guid=data.get("newest_guid"),
        last_poll_timestamp=data.get("last_poll_timestamp"),
    )


def save_state(state: PollState) -> None:
    path = config.state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "seen_guids": sorted(state.seen_guids),
        "newest_guid": state.newest_guid,
        "last_poll_timestamp": state.last_poll_timestamp,
    }
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)
