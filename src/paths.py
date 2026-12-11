import os
import sys
from pathlib import Path

BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


def resource_path(rel_path: str) -> str:
    """Resuelve rutas de assets tanto en desarrollo local como dentro de un .exe de PyInstaller."""
    if os.path.isabs(rel_path):
        return rel_path
    return str(BASE_DIR / rel_path)
