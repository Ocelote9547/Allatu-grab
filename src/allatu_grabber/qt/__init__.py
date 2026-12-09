"""Qt interface package for allatu-grabber.

Thin UI layer over the headless core. No download logic lives here.
"""

from .app import main

__all__ = ["main"]
