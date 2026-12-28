"""Надёжная запись и чтение JSON-файлов."""
import json, os, shutil, tempfile


def write_json(path, data):
    """Сначала пишем во временный файл, потом одним шагом заменяем старый."""
    handle, temp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.remove(temp)


def read_json(path):
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print(f"[ФАЙЛ] {path.name} не читается: {error}. Копия сохранена в {path.name}.bad")
        shutil.copy(path, path.with_name(path.name + ".bad"))
        return {}