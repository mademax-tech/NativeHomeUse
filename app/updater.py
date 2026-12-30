"""Обновления из GitHub Releases: запускается только установщик с вашей подписью."""
import base64, hashlib, json, os, re, sys, threading, urllib.parse, urllib.request

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QVBoxLayout

import i18n, onboarding, settings, theme
from paths import DATA_DIR
from version import VERSION

REPO = "mademax-tech/NativeHomeUse"
PUBLIC_KEY = "afyDaJjr5U0MMjGxpN6/l2jeAnxGeV+l+h3Mc8vR+VQ="
MAX_SIZE = 600 * 1024 * 1024
TEXT = {  # ru, uk, en
    "title": ("Доступно обновление", "Доступне оновлення", "Update available"),
    "sub": ("Я стал ещё лучше: {old} → {new}", "Я став ще кращим: {old} → {new}", "I got even better: {old} → {new}"),
    "go": ("Обновить", "Оновити", "Update"), "later": ("Позже", "Пізніше", "Later"),
    "load": ("Загружаю обновление…", "Завантажую оновлення…", "Downloading update…"),
    "check": ("Проверяю подпись…", "Перевіряю підпис…", "Verifying signature…"),
    "run": ("Всё проверено. Запускаю установку…", "Все перевірено. Запускаю встановлення…",
            "Verified. Starting the installer…"),
    "fail": ("Не получилось. Ничего не установлено.", "Не вдалося. Нічого не встановлено.",
             "Something failed. Nothing was installed."),
}


def tr(key, **values):
    column = {"Русский": 0, "Українська": 1}.get(settings.values.get("lang"), 2)
    return TEXT[key][column].format(**values)


def number(version):
    if not re.fullmatch(r"\d{1,4}(\.\d{1,4}){2}", str(version)):
        raise ValueError("bad version")
    return tuple(map(int, version.split(".")))


def trusted(url):
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""
    if parts.scheme != "https" or not (host == "github.com" or host.endswith(".githubusercontent.com")):
        raise ValueError(f"untrusted address: {host}")
    return url


class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, url):
        return super().redirect_request(request, fp, code, message, headers, trusted(url))


def fetch(url):
    request = urllib.request.Request(trusted(url), headers={"User-Agent": "NativeHomeUse"})
    return urllib.request.build_opener(Redirects).open(request, timeout=30)


def verify(data, signature, public_key):
    """Бросает исключение, если описание релиза подписано не вашим ключом."""
    raw_key = base64.b64decode(public_key, validate=True)
    raw_signature = base64.b64decode(signature, validate=True)
    if len(raw_key) != 32 or len(raw_signature) != 64:
        raise ValueError("bad Ed25519 key or signature length")
    key = Ed25519PublicKey.from_public_bytes(raw_key)
    key.verify(raw_signature, data)
    info = json.loads(data)
    if not isinstance(info, dict):
        raise ValueError("bad manifest")
    number(info.get("version"))
    size = info.get("size")
    digest_value = info.get("sha256")
    notes = info.get("notes", [])
    if (not isinstance(size, int) or isinstance(size, bool) or not 0 < size <= MAX_SIZE
            or not isinstance(digest_value, str) or not re.fullmatch(r"[0-9a-f]{64}", digest_value)
            or not isinstance(notes, list) or len(notes) > 6
            or any(not isinstance(note, str) or len(note) > 160 for note in notes)):
        raise ValueError("bad manifest")
    return info


def latest():
    base = f"https://github.com/{REPO}/releases/latest/download/"
    with fetch(base + "update.json") as response:
        data = response.read(65536)
    with fetch(base + "update.json.sig") as response:
        signature = response.read(1024)
    info = verify(data, signature, PUBLIC_KEY)
    return info if number(info["version"]) > number(VERSION) else None   # без отката на старую


def digest(path):
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def download(info, progress, cancelled):
    name = f"NativeHomeUse-Setup-{info['version']}.exe"       # имя строим сами
    folder = DATA_DIR / "updates"
    folder.mkdir(parents=True, exist_ok=True)
    part, target = folder / (name + ".part"), folder / name
    try:
        url = f"https://github.com/{REPO}/releases/download/v{info['version']}/{name}"
        done = 0
        with fetch(url) as response, open(part, "wb") as file:
            while chunk := response.read(65536):
                done += len(chunk)
                if cancelled.is_set() or done > info["size"]:
                    raise ValueError("cancelled or wrong size")
                file.write(chunk)
                progress(done / info["size"])
        if done != info["size"] or digest(part) != info["sha256"]:
            raise ValueError("checksum mismatch")
        os.replace(part, target)
        return target
    finally:
        part.unlink(missing_ok=True)


class Signals(QObject):
    found = Signal(object)
    progress = Signal(float)
    done = Signal(object)


class CheckSignals(QObject):
    finished = Signal(object, object)


class Ring(onboarding.Orb):
    """Шар из мастера с кольцом загрузки вокруг."""
    def __init__(self):
        super().__init__()
        self.setFixedHeight(150)
        self.value = self.goal = -1.0

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.goal < 0:
            return
        self.value = max(0, self.value) + (self.goal - max(0, self.value)) * .15
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        ring = QRectF(self.width() / 2 - 50, 10, 100, 100)
        p.setPen(QPen(QColor(128, 128, 128, 60), 6))
        p.drawEllipse(ring)
        p.setPen(QPen(QColor(theme.accent()), 6, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(ring, 90 * 16, -int(360 * 16 * self.value))
        p.setPen(QColor(theme.t()["text"]))
        p.drawText(QRectF(0, 122, self.width(), 24), Qt.AlignCenter, f"{self.value:.0%}")


class Window(QDialog):
    paintEvent = onboarding.Wizard.paintEvent              # та же карточка и стекло
    showEvent = onboarding.Wizard.showEvent
    mousePressEvent = onboarding.Wizard.mousePressEvent
    mouseMoveEvent = onboarding.Wizard.mouseMoveEvent
    mouseReleaseEvent = onboarding.Wizard.mouseReleaseEvent

    def __init__(self, info):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.info, self.drag, self.cancel = info, None, threading.Event()
        self.signals = Signals()
        self.resize(460, 500)
        self.move(QApplication.primaryScreen().availableGeometry().center() - self.rect().center())
        box = QVBoxLayout(self)
        box.setContentsMargins(36, 30, 36, 30)
        self.ring = Ring()
        box.addWidget(self.ring)
        notes = info.get("notes") or []
        self.title = QLabel(tr("title"))
        self.title.setStyleSheet("font-size: 26px; font-weight: 600;")
        self.text = QLabel(tr("sub", old=VERSION, new=info["version"]))
        self.notes = QLabel("\n".join(f"✦ {str(n)[:90]}" for n in notes[:6]))
        for label in (self.title, self.text, self.notes):
            label.setTextFormat(Qt.PlainText)
            label.setWordWrap(True)
            label.setAlignment(Qt.AlignCenter)
            box.addWidget(label)
        box.addStretch()
        row = QHBoxLayout()
        self.later = onboarding.button(tr("later"), self.reject, row)
        self.go = onboarding.button(tr("go"), self.start, row)
        self.go.setObjectName("main")
        for item in (self.later, self.go):
            item.setMinimumHeight(42)
        box.addLayout(row)
        self.signals.progress.connect(self.advance)
        self.signals.done.connect(self.install)
        self.timer = QTimer(self, interval=30, timeout=self.tick)
        self.timer.start()

    def tick(self):
        self.ring.t += .03
        self.ring.update()

    def advance(self, value):
        self.ring.goal = value
        if value >= 1:
            self.text.setText(tr("check"))

    def start(self):
        self.go.hide()
        self.notes.hide()
        self.text.setText(tr("load"))
        self.ring.goal = 0

        def work():
            try:
                result = download(self.info, self.signals.progress.emit, self.cancel)
            except Exception as error:
                print(f"[UPDATE] {error}")
                result = None
            self.signals.done.emit(result)
        threading.Thread(target=work, daemon=True).start()

    def install(self, path):
        if self.cancel.is_set():
            return
        if path is None or digest(path) != self.info["sha256"]:      # ещё раз перед запуском
            self.text.setText(tr("fail"))
            self.ring.goal = -1
            return
        self.text.setText(tr("run"))
        self.later.setEnabled(False)
        self.ring.celebrate()
        QTimer.singleShot(1600, lambda: self.launch(path))

    def launch(self, path):
        try:
            os.startfile(path, arguments="/SILENT /NORESTART")
            QApplication.quit()
        except OSError as error:                 # например, отклонили запрос Windows
            print(f"[UPDATE] {error}")
            self.text.setText(tr("fail"))
            self.later.setEnabled(True)

    def done(self, result):
        self.cancel.set()
        super().done(result)


_signals = _window = _check_signals = None
_checking = False


def present(hud, info):
    global _window
    if onboarding.active.is_set():
        return
    if _window is not None and _window.isVisible():
        _window.raise_()
        _window.activateWindow()
        return
    _window = Window(info)
    _window.show()
    hud.set_capture_visibility(settings.values["capture_allowed"])


def check_now(hud, button, status):
    """Запустить ту же проверку, что и при старте, по запросу из настроек."""
    global _check_signals, _checking, _window
    if not (REPO and PUBLIC_KEY and getattr(sys, "frozen", False)
            and settings.values.get("wizard_done")):
        i18n.set_text(status, "Проверка доступна в установленной версии.")
        return
    if _checking:
        return
    _checking = True
    button.setEnabled(False)
    i18n.set_text(status, "Проверяю обновления…")
    _check_signals = CheckSignals()

    def finish(info, error):
        global _checking
        _checking = False
        button.setEnabled(True)
        if error is not None:
            print(f"[UPDATE] {error}")
            i18n.set_text(status, "Не удалось проверить обновления. Попробуйте позже.")
            return
        if info is None:
            i18n.set_text(status, "У вас актуальная версия")
            return
        i18n.set_text(status, f"Доступно обновление: {info['version']}")
        present(hud, info)

    _check_signals.finished.connect(finish)

    def work():
        try:
            info = latest()
        except Exception as error:
            _check_signals.finished.emit(None, str(error))
        else:
            _check_signals.finished.emit(info, None)

    threading.Thread(target=work, daemon=True).start()


def start(hud):
    """Тихая проверка при запуске. Первый запуск (мастер) не трогаем."""
    global _signals
    if not (REPO and PUBLIC_KEY and getattr(sys, "frozen", False) and settings.values.get("wizard_done")):
        return

    def show(info):
        present(hud, info)

    _signals = Signals()
    _signals.found.connect(show)

    def work():
        try:
            info = latest()
            if info:
                _signals.found.emit(info)
        except Exception as error:               # нет сети или плохая подпись: молчим
            print(f"[UPDATE] {error}")
    threading.Thread(target=work, daemon=True).start()
