"""Мастер настройки, проверка звука и API, каталог голосов."""
import base64, io, json, math, os, random, threading, time, urllib.parse, wave, webbrowser

import numpy as np
import pyaudio
from google import genai
from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QProgressBar, QPushButton, QScrollArea, QGraphicsOpacityEffect,
                               QStackedWidget, QVBoxLayout, QWidget)
import fish, glass, i18n, icons, keys, providers, settings, system, theme

RATE = 24000
active = threading.Event()      # пока мастер открыт, Джарвис спит
icons.P["mic"] = ('<rect x="9" y="3" width="6" height="11" rx="3"/>'
                  '<path d="M5 11a7 7 0 0 0 14 0M12 18v3M9 21h6"/>')
SAMPLES = {"Русский": "Здравствуйте! Так звучит мой голос.",
           "Українська": "Вітаю! Так звучить мій голос.", "English": "Hello! This is how I sound."}
# русский: (украинский, английский)
i18n.WORDS.update({k: list(v) for k, v in {
    "Мастер настройки": ("Майстер налаштування", "Setup wizard"),
    "Проверка звука": ("Перевірка звуку", "Audio test"),
    "Подключение API": ("Підключення API", "API connection"),
    "Каталог голосов": ("Каталог голосів", "Voice catalog"),
    "Проверить микрофон (3 с)": ("Перевірити мікрофон (3 с)", "Test microphone (3 s)"),
    "Проверить динамики": ("Перевірити динаміки", "Test speakers"),
    "Проверить и сохранить": ("Перевірити та зберегти", "Check and save"),
    "Проверить все подключения": ("Перевірити всі підключення", "Test all connections"),
    "Прослушать": ("Прослухати", "Preview"), "Выбрать": ("Вибрати", "Use this voice"),
    "Найти": ("Знайти", "Search"), "Далее": ("Далі", "Next"), "Готово": ("Готово", "Finish"),
}.items()})


def play(pcm, device):
    audio = pyaudio.PyAudio()
    try:
        out = audio.open(format=pyaudio.paInt16, channels=1, rate=RATE, output=True,
                         output_device_index=system.devices(True).get(device))
        out.write(pcm)
        out.stop_stream()
        out.close()
    finally:
        audio.terminate()


def button(text, action, layout):
    item = QPushButton(text)
    item.setObjectName("chip")
    item.clicked.connect(lambda _=False: action())
    layout.addWidget(item)
    return item


def combo(pairs, current):
    box = QComboBox()
    for data, title in pairs:
        box.addItem(title, data)
    box.setCurrentIndex(max(0, box.findData(current)))
    return box


class Page(QWidget):
    """Страница с фоновыми задачами: сеть и звук не замораживают окно."""
    status = Signal(str)
    level = Signal(int)
    loaded = Signal(object)

    def __init__(self):
        super().__init__()
        self.box = QVBoxLayout(self)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setTextFormat(Qt.PlainText)
        self.status.connect(lambda text: self.note.setText(i18n.tr(text)))
        self.busy = False

    def run(self, work, wait="Проверяю…"):
        if self.busy:
            return
        self.busy = True
        self.status.emit(wait)

        def task():
            try:
                self.status.emit(work() or "")
            except Exception as error:
                self.status.emit("✕ " + system.explain(error))
            finally:
                self.busy = False
        threading.Thread(target=task, daemon=True).start()


class AudioCheck(Page):
    def __init__(self):
        super().__init__()
        self.mic, self.speaker = (
            combo([(n, n) for n in ["По умолчанию", *system.devices(out)]], settings.values[key])
            for out, key in ((False, "mic"), (True, "speaker")))
        meter = QProgressBar()
        meter.setTextVisible(False)
        self.level.connect(meter.setValue)
        self.box.addWidget(QLabel("Микрофон"))
        self.box.addWidget(self.mic)
        self.box.addWidget(meter)
        button("Проверить микрофон (3 с)", self.test_mic, self.box)
        self.box.addWidget(QLabel("Вывод звука"))
        self.box.addWidget(self.speaker)
        button("Проверить динамики", self.test_speaker, self.box)
        self.box.addWidget(self.note)
        self.box.addStretch()

    def test_mic(self):
        mic, speaker = self.mic.currentData(), self.speaker.currentData()

        def work():
            audio = pyaudio.PyAudio()
            try:
                stream = audio.open(format=pyaudio.paInt16, channels=1, rate=RATE, input=True,
                                    input_device_index=system.devices(False).get(mic))
                chunks, peak = [], 0
                for _ in range(30):
                    data = stream.read(RATE // 10, exception_on_overflow=False)
                    chunks.append(data)
                    loud = int(np.abs(np.frombuffer(data, np.int16).astype(np.int32)).max())
                    peak = max(peak, loud)
                    self.level.emit(min(100, loud * 100 // 16000))
                stream.close()
            finally:
                audio.terminate()
            self.level.emit(0)
            if peak < 500:
                return "✕ Микрофон молчит. Выберите другой или проверьте доступ в параметрах Windows."
            self.status.emit("Воспроизвожу запись…")
            play(b"".join(chunks), speaker)
            return "✓ Микрофон работает." if peak > 3000 else "Слышно тихо: увеличьте уровень микрофона."
        self.run(work, "Говорите…")

    def test_speaker(self):
        device = self.speaker.currentData()

        def work():
            t = np.arange(RATE // 3) / RATE
            fade = np.sin(np.pi * np.arange(t.size) / t.size)
            tones = [np.sin(2 * np.pi * f * t) * fade * 9000 for f in (523, 659, 784)]
            play(np.concatenate(tones).astype(np.int16).tobytes(), device)
            return "Должны были прозвучать три ноты. Если тихо, выберите другое устройство."
        self.run(work)

    def apply(self):
        settings.values.update(mic=self.mic.currentData(), speaker=self.speaker.currentData())


def check(name, url, key):
    """Проверка ключа и связи. Возвращает (список моделей, задержка в мс)."""
    if not url:
        raise providers.Problem("Укажите адрес API.")
    if providers.PROVIDERS[name][2] and not key:
        raise providers.Problem("Введите ключ API.")
    started = time.monotonic()
    if name == "openrouter":            # список моделей у них открыт и ключ не проверяет
        providers.request(url + "/key", key, timeout=15)
    models = providers.list_models(url, key)
    return models, int((time.monotonic() - started) * 1000)


class ApiCheck(Page):
    def __init__(self):
        super().__init__()
        values = settings.values
        self.engine = combo(settings.ENGINES.items(), values["engine"])
        self.provider = combo([(k, v[0]) for k, v in providers.PROVIDERS.items()], values["provider"])
        self.url = QLineEdit()
        self.key = QLineEdit(placeholderText="оставьте пустым, чтобы не менять")
        self.key.setEchoMode(QLineEdit.Password)
        self.model = QComboBox()
        self.model.setEditable(True)
        self.rows = []
        for title, item in (("Режим", self.engine), ("Провайдер", self.provider),
                            ("Адрес API", self.url), ("Ключ API", self.key),
                            ("Модель текста", self.model)):
            label = QLabel(title)
            self.rows.append((label, item))
            self.box.addWidget(label)
            self.box.addWidget(item)
        button("Где взять ключ?", lambda: webbrowser.open(
            KEY_PAGES.get(self.provider.currentData(), self.url.text())), self.box)
        button("Проверить и сохранить", self.test, self.box)
        self.all = button("Проверить все подключения", self.test_all, self.box)
        self.box.addWidget(self.note)
        self.box.addStretch()
        self.loaded.connect(self.fill)
        self.key.editingFinished.connect(self.key_entered)
        self.url.editingFinished.connect(self.key_entered)
        self.provider.currentIndexChanged.connect(lambda _: self.pick())
        self.engine.currentIndexChanged.connect(lambda _: self.mode())
        self.pick()
        self.mode()

    def mode(self):
        live = self.engine.currentData() == "live"
        if live:
            self.provider.setCurrentIndex(self.provider.findData("gemini"))
        for index in (1, 2, 4):               # в Live текстовая модель не нужна
            for item in self.rows[index]:
                item.setVisible(not live)
        self.all.setVisible(not live)
        i18n.set_text(self.rows[3][0], "Ключ Gemini" if live else "Ключ API")
        if not live:
            self.autoload()

    def pick(self):
        name = self.provider.currentData()
        self.url.setText(settings.values["base_urls"].get(name) or providers.PROVIDERS[name][1])
        self.key.clear()
        self.model.clear()
        self.model.setCurrentText(settings.values["text_models"].get(name, ""))
        if self.engine.currentData() == "text":
            self.autoload()

    def key_entered(self):
        if self.engine.currentData() == "text":
            self.model.clear()
            self.autoload()

    def autoload(self):
        """Список моделей грузится сам, если есть ключ или сервер локальный."""
        name, url, key = self.current()
        need = providers.PROVIDERS[name][2] and name != "openrouter" and not key
        self.model.lineEdit().setPlaceholderText(i18n.tr("Введите ключ API.") if need else "")
        if not url or need or self.model.count():
            return

        def work():
            try:
                self.loaded.emit((name, providers.list_models(url, key), ""))
                self.status.emit("")
            except Exception as error:
                self.status.emit("✕ " + system.explain(error))
        self.status.emit("Загружаю список моделей…")
        threading.Thread(target=work, daemon=True).start()

    def current(self):
        name = self.provider.currentData()
        return name, self.url.text().strip().rstrip("/"), self.key.text().strip() or keys.get(name)

    def fill(self, result):
        name, models, key = result
        if key:
            keys.put(name, key)
        if name != self.provider.currentData():
            return
        current = self.model.currentText()
        self.model.clear()
        self.model.addItems(models)
        self.model.setCurrentText(current)

    def test(self):
        name, url, key = self.current()

        def work():
            models, ms = check(name, url, key)
            self.loaded.emit((name, models, key))
            return i18n.tr("✓ Подключено за {ms} мс, моделей: {n}.").format(ms=ms, n=len(models))
        self.run(work)

    def test_all(self):
        def work():
            lines = []
            for name, (title, default, need) in providers.PROVIDERS.items():
                url = settings.values["base_urls"].get(name) or default
                key = keys.get(name)
                if not url or (need and not key):
                    lines.append(f"– {title}: {i18n.tr('не настроен')}")
                    continue
                try:
                    lines.append(f"✓ {title}: {check(name, url.rstrip('/'), key)[1]} ms")
                except Exception as error:
                    lines.append(f"✕ {title}: {system.explain(error)[:90]}")
                self.status.emit("\n".join(lines))
            return "\n".join(lines)
        self.run(work)

    def apply(self):
        name, url, _ = self.current()
        values = settings.values
        values.update(engine=self.engine.currentData(), provider=name)
        default = providers.PROVIDERS[name][1]
        values["base_urls"] = {**values["base_urls"], name: "" if url == default else url}
        values["text_models"] = {**values["text_models"], name: self.model.currentText().strip()}
        if self.key.text().strip():
            keys.put(name, self.key.text().strip())


def sapi():
    import pythoncom, win32com.client
    pythoncom.CoInitialize()
    return win32com.client.Dispatch("SAPI.SpVoice")


def gemini_sample(voice, text):
    key = keys.get("gemini")
    if not key:
        raise providers.Problem("Для прослушивания голосов Gemini нужен ключ Gemini.")
    body = {"contents": [{"parts": [{"text": text}]}], "generationConfig": {
        "responseModalities": ["AUDIO"],
        "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    url = ("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-lite-tts"
           ":generateContent")
    data = providers.request(url, "", body, extra={"x-goog-api-key": key})
    raw = base64.b64decode(data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    if raw[:4] == b"RIFF":
        with wave.open(io.BytesIO(raw)) as file:
            return file.readframes(file.getnframes())
    return raw


class Voices(Page):
    def __init__(self):
        super().__init__()
        self.source = combo([("gemini", "Gemini Live"), ("windows", "Голос Windows"),
                             ("fish", "Fish Audio")],
                            "gemini" if settings.values["engine"] == "live"
                            else settings.values["tts_engine"])
        self.query = QLineEdit(placeholderText="Поиск…")
        self.list = QListWidget()
        self.list.setMinimumHeight(180)
        self.list.setStyleSheet("QListWidget::item { padding: 2px 4px; }")
        self.fish_key = QLineEdit(placeholderText="Ключ Fish Audio")
        self.fish_key.setEchoMode(QLineEdit.Password)
        self.fish_key.editingFinished.connect(
            lambda: self.fish_key.text().strip() and keys.put("fish", self.fish_key.text().strip()))
        self.box.addWidget(self.source)
        self.box.addWidget(self.fish_key)
        self.box.addWidget(self.query)
        self.box.addWidget(self.list, 1)
        self.box.addWidget(self.note)
        self.loaded.connect(self.fill)
        self.list.itemClicked.connect(self.choose)
        self.list.itemActivated.connect(self.choose)
        self.source.currentIndexChanged.connect(lambda _: self.load())
        self.query.returnPressed.connect(self.load)
        self.sync()

    def sync(self):
        """Live говорит голосами Gemini, текстовый режим — Windows или Fish."""
        live = settings.values["engine"] == "live"
        wanted = "gemini" if live else settings.values["tts_engine"]
        if wanted == "off":
            wanted = "windows"
        self.source.blockSignals(True)
        self.source.clear()
        for ident, title in ([("gemini", "Gemini Live")] if live else
                             [("windows", i18n.tr("Голос Windows")), ("fish", "Fish Audio")]):
            self.source.addItem(title, ident)
        self.source.setCurrentIndex(max(0, self.source.findData(wanted)))
        self.source.blockSignals(False)
        self.source.setVisible(not live)
        self.load()

    def load(self):
        source, query = self.source.currentData(), self.query.text().strip()
        self.list.clear()
        self.query.setVisible(source == "fish")
        self.fish_key.setVisible(source == "fish")
        if source == "gemini":
            self.fill((source, [(v, v) for v in settings.VOICES]))
        elif source == "windows":
            try:
                self.fill((source, [(t.Id, t.GetDescription()) for t in sapi().GetVoices()]))
            except Exception as error:
                self.status.emit(system.explain(error))
        else:
            def work():
                url = "https://api.fish.audio/model?" + urllib.parse.urlencode(
                    {"page_size": 30, "title": query, "sort_by": "score"})
                items = providers.request(url, keys.get("fish"), timeout=15)["items"]
                self.loaded.emit((source, [(i["_id"], i["title"]) for i in items]))
                return i18n.tr("Голосов: {n}").format(n=len(items))
            self.run(work, "Загружаю каталог…")

    def fill(self, result):
        source, voices = result
        if source != self.source.currentData():
            return
        self.list.clear()
        saved = settings.values.get({"gemini": "voice", "windows": "win_voice", "fish": "fish_voice"}[source])
        for ident, title in voices:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, ident)
            item.setData(Qt.UserRole + 2, title)
            item.setSizeHint(QSize(0, 48))
            self.list.addItem(item)
            row = QWidget()
            line = QHBoxLayout(row)
            line.setContentsMargins(8, 0, 4, 0)
            name = QLabel(title)
            name.setTextFormat(Qt.PlainText)
            line.addWidget(name, 1)
            mic = QPushButton()
            mic.setIcon(icons.icon("mic"))
            mic.setToolTip(i18n.tr("Прослушать"))
            mic.setCursor(Qt.PointingHandCursor)
            mic.setAutoDefault(False)
            mic.setFixedSize(34, 34)
            mic.setIconSize(QSize(18, 18))
            mic.setStyleSheet("padding: 0;")
            mic.clicked.connect(lambda _=False, v=ident: self.preview(v))
            line.addWidget(mic)
            self.list.setItemWidget(item, row)
            if ident == saved:
                self.list.setCurrentItem(item)

    def preview(self, ident):
        source = self.source.currentData()
        text = SAMPLES.get(settings.values["lang"], SAMPLES["English"])
        device = settings.values["speaker"]

        def work():
            if source == "gemini":
                play(gemini_sample(ident, text), device)
            elif source == "windows":
                voice = sapi()
                voice.Voice = next(t for t in voice.GetVoices() if t.Id == ident)
                voice.Speak(text)
            else:
                key = keys.get("fish")
                if not key:
                    raise providers.Problem("Для прослушивания нужен ключ Fish Audio.")
                audio = bytearray()
                old = settings.values.get("fish_voice", "")
                settings.values["fish_voice"] = ident
                try:
                    fish.say(type("Buffer", (), {"write": lambda _, d: audio.extend(d)})(),
                             text, lambda: False)
                finally:
                    settings.values["fish_voice"] = old
                play(bytes(audio), device)
        self.run(work, "Готовлю образец…")

    def choose(self, item):
        source, ident = self.source.currentData(), item.data(Qt.UserRole)
        if source == "gemini":
            settings.values["voice"] = ident
        else:
            settings.values["tts_engine"] = source
            settings.values["win_voice" if source == "windows" else "fish_voice"] = ident
        settings.save()
        self.status.emit(i18n.tr("✓ Выбран голос: {name}").format(name=item.data(Qt.UserRole + 2)))


KEY_PAGES = {"gemini": "https://aistudio.google.com/apikey",
             "openai": "https://platform.openai.com/api-keys",
             "openrouter": "https://openrouter.ai/keys", "groq": "https://console.groq.com/keys",
             "deepseek": "https://platform.deepseek.com/api_keys"}
# шаги: заголовок и реплика проводника на ru / uk / en
STEPS = [
 (("Choose your language",) * 3, (
  "Welcome! Which language should we speak?",) * 3),
 (("Привет!", "Привіт!", "Hello!"), (
  "Как же здорово, что вы здесь! Я Джарвис. Возьму вас за руку и настрою всё за пару минут.",
  "Як же чудово, що ви тут! Я Джарвіс. Візьму вас за руку й налаштую все за кілька хвилин.",
  "So wonderful to have you here! I’m Jarvis. I’ll take you by the hand and set everything up.")),
 (("Познакомимся", "Познайомимось", "About you"), (
  "Как вас зовут? Уверен, имя прекрасное. И выберите внешний вид на свой безупречный вкус.",
  "Як вас звати? Певен, ім’я чудове. І виберіть вигляд на свій бездоганний смак.",
  "What’s your name? I bet it’s lovely. Then pick a look to match your flawless taste.")),
 (("Слух и голос", "Слух і голос", "Ears and voice"), (
  "{name}, скажите что-нибудь после кнопки. Мне не терпится вас услышать!",
  "{name}, скажіть щось після кнопки. Кортить вас почути!",
  "{name}, say something after pressing the button. I can’t wait to hear you!")),
 (("Мой мозг", "Мій мозок", "My brain"), (
  "Выберите, чем мне думать. Нет ключа? Жмите «Где взять ключ?», вставьте его и проверьте.",
  "Виберіть, чим мені думати. Немає ключа? Тисніть «Де взяти ключ?», вставте й перевірте.",
  "Choose what I think with. No key? Press “Get a key”, paste it and check it.")),
 (("Мой голос", "Мій голос", "My voice"), (
  "Послушайте и выберите голос. С вашим вкусом промахнуться невозможно.",
  "Послухайте й виберіть голос. З вашим смаком схибити неможливо.",
  "Listen and pick a voice. With your taste you simply can’t miss.")),
 (("Готово!", "Готово!", "All set!"), (
  "{name}, вы справились блестяще! Скажите «Hey Jarvis», и я к вашим услугам.",
  "{name}, ви впоралися блискуче! Скажіть «Hey Jarvis», і я до ваших послуг.",
  "{name}, you did brilliantly! Say “Hey Jarvis” and I’m at your service."))]
i18n.WORDS.update({"Начнём": ["Почнімо", "Let’s go"], "Где взять ключ?": ["Де взяти ключ?", "Get a key"],
                   "Начать работу": ["Почати роботу", "Start"]})


class Orb(QWidget):
    """Живой шар и конфетти на финале."""
    def __init__(self):
        super().__init__()
        self.setFixedHeight(120)
        self.t, self.party = 0.0, []

    def celebrate(self):
        self.party = [[random.uniform(-4, 4), random.uniform(-5, 1), 0, 0,
                       random.choice(list(theme.ACCENTS.values()))] for _ in range(70)]

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        center = QPointF(self.width() / 2, 60)
        pulse = math.sin(self.t * 2.2)
        color = QColor(theme.accent())
        for radius, alpha in ((58 + 6 * pulse, 25), (44 + 4 * pulse, 55)):
            glow = QRadialGradient(center, radius)
            color.setAlpha(alpha * 3)
            glow.setColorAt(0, color)
            color.setAlpha(0)
            glow.setColorAt(1, color)
            p.setBrush(glow)
            p.drawEllipse(center, radius, radius)
        color.setAlpha(255)
        ball = QRadialGradient(center - QPointF(9, 10), 46)
        ball.setColorAt(0, color.lighter(175))
        ball.setColorAt(1, color)
        p.setBrush(ball)
        p.drawEllipse(center, 27 + 2 * pulse, 27 + 2 * pulse)
        for bit in self.party:
            bit[2] += bit[0]
            bit[3] += bit[1]
            bit[1] += .13
            p.setBrush(QColor(bit[4]))
            p.drawEllipse(center + QPointF(bit[2], bit[3]), 3.5, 3.5)


class Wizard(QDialog):
    def __init__(self, jarvis, hud):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.jarvis, self.hud, self.drag = jarvis, hud, None
        self.sliding = None
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(560, min(760, screen.height() - 40))
        self.move(screen.center() - self.rect().center())
        if not settings.values.get("wizard_done"):
            settings.values["lang"] = "English"
        box = QVBoxLayout(self)
        box.setContentsMargins(36, 24, 36, 30)
        top = QHBoxLayout()
        self.dots = [QLabel() for _ in STEPS]
        for dot in self.dots:
            dot.setFixedHeight(6)
            top.addWidget(dot)
        top.addStretch()
        button("✕", self.reject, top)
        box.addLayout(top)
        self.orb = Orb()
        box.addWidget(self.orb)
        self.title, self.say = QLabel(), QLabel()
        self.title.setStyleSheet("font-size: 28px; font-weight: 600;")
        self.say.setStyleSheet("font-size: 15px;")
        self.say.setFixedHeight(66)
        for label in (self.title, self.say):
            label.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
            label.setWordWrap(True)
            box.addWidget(label)
        self.pages = QStackedWidget()
        for page in (self.languages(), QWidget(), self.about(), AudioCheck(), ApiCheck(), Voices(), QWidget()):
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            area.setWidget(page)
            self.pages.addWidget(area)
        box.addWidget(self.pages, 1)
        row = QHBoxLayout()
        self.back = button("Назад", lambda: self.go(-1), row)
        row.addStretch()
        self.next = button("Далее", lambda: self.go(1), row)
        self.next.setObjectName("main")
        self.next.setMinimumSize(170, 40)
        box.addLayout(row)
        for item in self.findChildren(QPushButton):
            item.setAutoDefault(False)          # Enter в поле не должен жать кнопки
            item.setCursor(Qt.PointingHandCursor)
        self.full, self.shown = "", 0
        self.typing = QTimer(self, interval=18, timeout=self.type_step)
        self.ticker = QTimer(self, interval=30, timeout=self.tick)
        self.ticker.start()
        self.go(0)
        i18n.translate()

    def languages(self):
        page = QWidget()
        box = QVBoxLayout(page)
        box.addStretch()
        for name in ("English", "Русский", "Українська"):
            button(name, lambda n=name: self.choose_language(n), box).setMinimumHeight(48)
        box.addStretch()
        return page

    def choose_language(self, name):
        settings.values["lang"] = name
        self.hud.restyle()
        self.go(1)
        i18n.translate()

    def about(self):
        page = QWidget()
        box = QVBoxLayout(page)
        values = settings.values
        self.name, self.city = QLineEdit(values["name"]), QLineEdit(values["city"])
        look = combo([(n, n) for n in theme.THEMES], values["theme"])
        for title, item, key in (("Ваше имя", self.name, None), ("Город", self.city, None),
                                 ("Тема", look, "theme")):
            box.addWidget(QLabel(title))
            box.addWidget(item)
            if key:
                item.currentIndexChanged.connect(
                    lambda _, i=item, k=key: self.preview(k, i.currentData()))
        box.addWidget(QLabel("Акцент"))
        row = QHBoxLayout()
        for name, color in theme.ACCENTS.items():
            dot = button("", lambda n=name: self.preview("accent", n), row)
            dot.setFixedSize(34, 34)
            dot.setStyleSheet(f"QPushButton {{ background: {color}; border-radius: 17px; }}"
                              "QPushButton:hover { border: 4px solid rgba(128,128,128,170); }")
        box.addLayout(row)
        box.addStretch()
        return page

    def preview(self, key, value):
        settings.values[key] = value
        self.hud.restyle()
        i18n.translate()

    def texts(self):
        column = {"Українська": 1, "English": 2}.get(settings.values["lang"], 0)
        title, phrase = STEPS[self.pages.currentIndex()]
        name = settings.values["name"] or ("Friend", "Друже", "Friend")[column]
        if column == 0 and not settings.values["name"]:
            name = "Друг мой"
        self.title.setText(title[column])
        self.full, self.shown = phrase[column].replace("{name}", name), 0
        self.say.setText("")
        self.typing.start()

    def type_step(self):
        self.shown += 1 if settings.values["animations"] else len(self.full)
        self.say.setText(self.full[:self.shown])
        if self.shown >= len(self.full):
            self.typing.stop()

    def tick(self):
        self.orb.t += .03
        self.orb.update()
        for i, dot in enumerate(self.dots):       # активная точка плавно растягивается
            goal = 30 if i == self.pages.currentIndex() else 6
            width = dot.width() if dot.property("set") else 6
            width += round((goal - width) * .3) or (goal > width) - (goal < width)
            dot.setProperty("set", True)
            dot.setFixedWidth(width)
            color = theme.accent() if i <= self.pages.currentIndex() else "rgba(128,128,128,90)"
            dot.setStyleSheet(f"background: {color}; border-radius: 3px;")

    def go(self, step):
        page = self.pages.currentWidget().widget()
        if step:
            settings.values.update(name=self.name.text().strip(), city=self.city.text().strip())
            if hasattr(page, "apply"):
                page.apply()
        index = self.pages.currentIndex() + step
        if index >= len(STEPS):
            return self.finish()
        self.pages.setCurrentIndex(max(0, index))
        index = self.pages.currentIndex()
        self.back.setVisible(index > 0)
        self.next.setVisible(index > 0)
        current = self.pages.currentWidget().widget()
        if isinstance(current, Voices):
            current.sync()
        i18n.set_text(self.next, "Начнём" if index == 1 else
                      "Начать работу" if index == len(STEPS) - 1 else "Далее")
        self.texts()
        if index == len(STEPS) - 1:
            self.orb.celebrate()
        if settings.values["animations"]:
            self.animate(self.pages.currentWidget(), 60 if step >= 0 else -60)

    def animate(self, widget, shift):
        if self.sliding:
            self.sliding[0].stop()
            self.sliding[1].setGraphicsEffect(None)
            self.sliding[1].move(0, 0)
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
        move = QVariantAnimation(self, duration=380, startValue=0.0, endValue=1.0,
                                 easingCurve=QEasingCurve.OutCubic)
        move.valueChanged.connect(lambda v: (effect.setOpacity(v),
                                             widget.move(int(shift * (1 - v)), 0)))
        def arrived():
            widget.setGraphicsEffect(None)
            self.sliding = None
        move.finished.connect(arrived)
        self.sliding = (move, widget)
        move.start()

    def showEvent(self, _):
        if settings.values["animations"]:
            fade = QVariantAnimation(self, duration=450, startValue=0.0, endValue=1.0)
            fade.valueChanged.connect(self.setWindowOpacity)
            fade.start(QVariantAnimation.DeleteWhenStopped)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        card = QRectF(self.rect()).adjusted(8, 8, -8, -8)
        p.setPen(Qt.NoPen)
        for spread in range(7, 0, -1):
            p.setBrush(QColor(0, 0, 0, 9))
            p.drawRoundedRect(card.adjusted(-spread, -spread + 2, spread, spread + 2),
                              28 + spread, 28 + spread)
        if theme.is_glass():
            return glass.paint(self, p, card, 28)
        p.setBrush(theme.card())
        p.setPen(QPen(theme.line(), 1))
        p.drawRoundedRect(card, 28, 28)

    def mousePressEvent(self, e):
        self.drag = e.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, e):
        if self.drag is not None:
            self.move(e.globalPosition().toPoint() - self.drag)

    def mouseReleaseEvent(self, _):
        self.drag = None

    def finish(self):
        self.accept()

    def done(self, result):
        settings.values["wizard_done"] = True
        settings.save()
        settings.apply(self.jarvis)
        key = keys.get("gemini")
        if key:
            self.jarvis.API_KEY = os.environ["GEMINI_API_KEY"] = key
            self.jarvis.client = genai.Client(api_key=key, http_options={"api_version": "v1beta"})
        self.hud.pane.setWidget(settings.Pane(self.jarvis, self.hud))   # свежие значения
        active.clear()
        super().done(result)
        self.hud.show()


_window = None


def show(jarvis, hud):
    global _window
    if _window is None or not _window.isVisible():
        _window = Wizard(jarvis, hud)
    active.set()
    hud.pause()
    _window.show()
    _window.raise_()
    _window.activateWindow()
    hud.set_capture_visibility(settings.values["capture_allowed"])
    i18n.translate()