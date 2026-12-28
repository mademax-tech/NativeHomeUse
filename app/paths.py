"""Writable per-user paths shared by source and packaged builds."""
import os
import shutil
from pathlib import Path

DATA_DIR = Path(os.getenv("APPDATA", Path.home() / "AppData" / "Roaming")) / "NativeHomeUse"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def user_file(name, legacy=None):
    path = DATA_DIR / name
    if not path.exists() and legacy is not None and Path(legacy).is_file():
        try:
            shutil.copy2(legacy, path)
        except OSError:
            pass
    return path
