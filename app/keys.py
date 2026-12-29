"""Ключи хранятся зашифрованными для вашей учётной записи Windows."""
import base64, json, os
from pathlib import Path

import win32crypt
from paths import user_file

PATH = user_file("keys.json", Path(__file__).with_name("keys.json"))


def _all():
    try:
        return json.loads(PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def get(name):
    try:
        blob = base64.b64decode(_all()[name])
        return win32crypt.CryptUnprotectData(blob, None, None, None, 0)[1].decode()
    except Exception:
        return ""


def put(name, value):
    data = _all()
    blob = win32crypt.CryptProtectData(value.encode(), name, None, None, None, 0)
    data[name] = base64.b64encode(blob).decode()
    PATH.write_text(json.dumps(data), encoding="utf-8")


def ensure():
    """Вызывается до import jarvis. Ключ необязателен: можно работать с другим провайдером."""
    key = get("gemini") or os.getenv("GEMINI_API_KEY")
    if key:
        if not get("gemini"):
            put("gemini", key)
        os.environ["GEMINI_API_KEY"] = key
