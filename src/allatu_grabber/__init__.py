"""allatu-grabber: core headless para descargar episodios Widevine de '¡Allá tú!'.

Paquete de logica (sin GUI). Ejecutable con ``python -m allatu_grabber``.
"""

from .config import AppSettings
from .env import Finding, FindingLevel, run_preflight
from .state import State
from .match import normalize, score, is_match, matching_terms
from .listing import Episode, fetch_episodes
from .grab import (
    GrabResult,
    AllatuGrabError,
    grab,
    STATE_DONE,
    STATE_FAILED,
    STATE_CANCELLED,
)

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
