"""Распознавание речи на компьютере: TinyASR (внутри Silero VAD и определение конца фразы)."""
import ctypes, gzip, hashlib, json, os, sys, urllib.request
from pathlib import Path

import numpy as np

from paths import DATA_DIR

COMMIT = "c2e03f26442ab2e4b9e14c3919a85eede2f86d84"     # модели берём из этой версии репозитория
SOURCE = f"https://raw.githubusercontent.com/dkaraush/tinyasr/{COMMIT}/models/"
FILES = {"en-ru-uk.tzf": "5215d4e6c90b9c119f1267862d83833ba5b6ea9c28c5df4ebefe4265e26f2f53",
         "silero_vad.onnx": "4f4fd094f7d05a852d037c5c190c91fd2c0b87047f4f788da63ad7322e7fbc13"}
MODEL_DIR = DATA_DIR / "stt"
_engine = None


def library_path():
    name = "tinyasr.dll" if os.name == "nt" else "libtinyasr.so"
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / name


def download(progress):
    """Скачивает модели один раз и проверяет контрольную сумму."""
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for name, digest in FILES.items():
        target = MODEL_DIR / name
        if target.is_file():
            continue
        progress("Скачиваю модель распознавания…")
        with urllib.request.urlopen(SOURCE + name + ".gz", timeout=30) as response:
            packed = response.read()
        if hashlib.sha256(packed).hexdigest() != digest:
            raise RuntimeError(f"Модель {name} скачалась повреждённой, попробуйте ещё раз.")
        temp = target.with_suffix(".part")
        temp.write_bytes(gzip.decompress(packed))
        os.replace(temp, target)


class Engine:
    def __init__(self):
        lib = ctypes.CDLL(str(library_path()))
        P, C, S = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t
        for name, result, args in (
                ("tinyasr_load_file", P, [C, C, C, S]),
                ("tinyasr_set_threads", None, [P, ctypes.c_uint32]),
                ("tinyasr_session_new", P, [P, C, P, ctypes.c_uint32, ctypes.c_int, C, S]),
                ("tinyasr_session_push", C, [P, ctypes.POINTER(ctypes.c_float), S]),
                ("tinyasr_session_finish", C, [P]),
                ("tinyasr_session_free", None, [P])):
            function = getattr(lib, name)
            function.restype, function.argtypes = result, args
        self.lib = lib
        error = ctypes.create_string_buffer(512)
        # пути в UTF-8: имя пользователя Windows может быть кириллицей
        self.models = lib.tinyasr_load_file(str(MODEL_DIR / "en-ru-uk.tzf").encode("utf-8"),
                                            str(MODEL_DIR / "silero_vad.onnx").encode("utf-8"), error, 512)
        if not self.models:
            raise RuntimeError(f"TinyASR: {error.value.decode('utf-8', 'replace')}")
        lib.tinyasr_set_threads(self.models, min(4, max(1, (os.cpu_count() or 2) // 2)))


def engine(progress=lambda text: None):
    global _engine
    if _engine is None:
        if not library_path().is_file():
            raise RuntimeError(f"Не найдена библиотека {library_path().name} рядом с программой.")
        download(progress)
        _engine = Engine()
    return _engine


class Utterance:
    """Одна фраза: кормим звуком, получаем черновик и признак конца."""
    def __init__(self, language):
        self.asr = engine()
        error = ctypes.create_string_buffer(512)
        self.session = self.asr.lib.tinyasr_session_new(
            self.asr.models, language.encode(), None, 0, 0, error, 512)
        if not self.session:
            raise RuntimeError(f"TinyASR: {error.value.decode('utf-8', 'replace')}")
        self.done_words, self.draft, self.ended = [], [], False

    def _apply(self, events):
        for event in events:
            kind = event.get("type")
            if kind == "commit":
                self.done_words += event["words"]
                self.draft = []
            elif kind == "replace":
                self.done_words, self.draft = event["words"], []
            elif kind == "partial":
                self.draft = event.get("open", []) + event.get("tail", [])

    def text(self):
        words = self.done_words + self.draft
        return "".join(("" if i == 0 or w.get("join") else " ") + w["text"]
                       for i, w in enumerate(words)).strip()

    def push(self, pcm):
        """pcm: 16 кГц, моно, 16 бит."""
        samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768
        pointer = samples.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
        before = self.text().rstrip(".!?…")
        events = json.loads(self.asr.lib.tinyasr_session_push(self.session, pointer, samples.size)
                            or b"[]")
        ended = any(e.get("type") == "eou" and e.get("p", 0) > 0.5 for e in events)
        self._apply(events)
        if ended:
            self.ended = True
        elif self.text().rstrip(".!?…") != before:
            self.ended = False                  # появились новые слова: говорят дальше

    def finish(self):
        if not self.session:
            return ""
        self._apply(json.loads(self.asr.lib.tinyasr_session_finish(self.session) or b"[]"))
        self.close()
        return self.text()

    def close(self):
        if self.session:
            self.asr.lib.tinyasr_session_free(self.session)
            self.session = None
