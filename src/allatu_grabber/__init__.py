"""allatu-grabber: core headless para descargar episodios Widevine de '¡Allá tú!'.

Paquete de logica (sin GUI). Ejecutable con ``python -m allatu_grabber``.
"""

# isort: skip_file

from .config import AppSettings
from .env import Finding, FindingLevel, run_preflight
from .grab import (
    AllatuGrabError,
    GrabResult,
    STATE_CANCELLED,
    STATE_DONE,
    STATE_FAILED,
    grab,
)
from .listing import Episode, fetch_episodes
from .match import is_match, matching_terms, normalize, score
from .state import State

__all__ = [
    "AppSettings",
    "Finding",
    "FindingLevel",
    "run_preflight",
    "State",
    "normalize",
    "score",
    "is_match",
    "matching_terms",
    "Episode",
    "fetch_episodes",
    "GrabResult",
    "AllatuGrabError",
    "grab",
    "STATE_DONE",
    "STATE_FAILED",
    "STATE_CANCELLED",
]
