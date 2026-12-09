"""Punto de entrada para el ejecutable de Windows de allatu-grabber (GUI)."""
from __future__ import annotations

import os
import sys

# Asegura que src/ esté en el path cuando se ejecuta como .exe empaquetado.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from allatu_grabber.qt.app import main

if __name__ == "__main__":
    raise SystemExit(main())
