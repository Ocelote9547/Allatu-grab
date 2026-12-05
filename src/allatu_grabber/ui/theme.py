"""Design tokens for the Allatu Grabber UI.

All user-facing colors live here so the QSS and any programmatic drawing share
a single source of truth. Values match the design spec exactly.
"""

from __future__ import annotations

from pathlib import Path

# Palette (design spec)
BG = "#0F1115"
SURFACE = "#161A20"
SURFACE_2 = "#1D2229"
BORDER = "#2A3038"
TEXT = "#E6E8EB"
MUTED = "#8B939E"
ACCENT = "#E11D2E"
ACCENT_HOVER = "#C91A28"
ACCENT_PRESSED = "#A71421"
SUCCESS = "#22C55E"
SUCCESS_HOVER = "#1FA84D"
WARNING = "#F59E0B"
WARNING_HOVER = "#D97706"
DANGER = "#EF4444"
DANGER_HOVER = "#DC2626"

# Layout tokens
SPACING = 8
RADIUS = 12
BORDER_WIDTH = 1
SIDEBAR_WIDTH = 76
HEADER_HEIGHT = 56
TOAST_DISMISS_MS = 5000

# Typography
FONT_UI = "Segoe UI Variable, Segoe UI, sans-serif"
FONT_MONO = "Cascadia Mono, Consolas, monospace"

# Resource locations
_HERE = Path(__file__).resolve().parent
RESOURCES_DIR = _HERE / "resources"
ICONS_DIR = RESOURCES_DIR / "icons"
THEME_QSS = RESOURCES_DIR / "theme.qss"
