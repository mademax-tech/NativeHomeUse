"""Настройки Джарвиса: вкладка в HUD и файл settings.json."""
import json, os, threading
from pathlib import Path

import keys
import store
from paths import user_file
from google import genai

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFormLayout, QLabel,
                               QHBoxLayout, QLineEdit, QPlainTextEdit, QPushButton, QSlider, QWidget)

PATH = user_file("settings.json", Path(__file__).with_name("settings.json"))
VOICES = ["Puck", "Charon", "Kore", "Fenrir", "Aoede", "Leda", "Orus", "Zephyr"]
WAKEWORDS = ["hey_jarvis", "alexa", "hey_mycroft", "hey_rhasspy"]
POSITIONS = ["по центру", "слева", "справа"]
values = {}


def load(jarvis):
    values.update(voice=jarvis.VOICE_NAME, model=jarvis.MODEL_NAME, wake=jarvis.WAKEWORD_NAME,
                  threshold=jarvis.WAKEWORD_THRESHOLD, silence=jarvis.SILENCE_TIMEOUT,
                  search=jarvis.USE_GOOGLE_SEARCH, barge=jarvis.ALLOW_BARGE_IN,
                  name="", city="Kyiv", extra="", position=POSITIONS[0], chat=True,
                  theme="Тёмная", accent="Небо", opacity=96, chat_height=340, animations=True,
                  capture_allowed=False, lang="English", errors=True,
                  mic="По умолчанию", speaker="По умолчанию", autostart=False,
                  engine="live", provider="gemini", text_models={}, base_urls={},
                  stt_lang="", tts_engine="windows", fish_voice="", fish_model="s2.1-pro-free")
    values.update(store.read_json(PATH))


def save():
    store.write_json(PATH, values)


def apply(jarvis):
    jarvis.VOICE_NAME = values["voice"]
    jarvis.MODEL_NAME = values["model"]
    jarvis.WAKEWORD_THRESHOLD = values["threshold"]
    jarvis.SILENCE_TIMEOUT = values["silence"]
    jarvis.USE_GOOGLE_SEARCH = values["search"]
    jarvis.ALLOW_BARGE_IN = values["barge"]


def install(jarvis):
    load(jarvis)
    apply(jarvis)
    jarvis.WAKEWORD_NAME = values["wake"]     # модель грузится только при запуске
    make_config = jarvis.make_live_config

    def personal_config():
        config = make_config()
        text = ""
        if values["name"]:
            text += f"\nПользователя зовут {values['name']}."
        if values["city"]:
            text += f"\nЕго город по умолчанию: {values['city']}."
        if values["extra"]:
            text += f"\nПОЖЕЛАНИЯ ПОЛЬЗОВАТЕЛЯ:\n{values['extra']}"
        config.system_instruction += text
        return config

    jarvis.make_live_config = personal_config


def place(window):
    screen = QApplication.primaryScreen().availableGeometry()
    x = {"слева": screen.left(), "справа": screen.right() - 540}.get(
        values["position"], screen.center().x() - 270)
    y = screen.top()
    if "pos" in values:                  # панель перетаскивали, не даём ей уехать за экран
        x = max(screen.left(), min(values["pos"][0], screen.right() - 540))
        y = max(screen.top(), min(values["pos"][1], screen.bottom() - 200))
    window.setGeometry(x, y, 540, screen.bottom() - y)


ENGINES = {"live": "Gemini Live (голос в голос)", "text": "Текстовая модель"}
STT_LANGS = {"": "Как язык интерфейса", "ru": "Русский", "uk": "Українська", "en": "English"}


TTS = {"windows": "Голос Windows", "fish": "Fish Audio", "off": "Без озвучки"}


class Pane(QWidget):
    models_ready = Signal(str, object, str)     # провайдер, список, ошибка

    def __init__(self, jarvis, window):
        super().__init__()
        self.jarvis, self.window_ = jarvis, window
        form = QFormLayout(self)
        form.setRowWrapPolicy(QFormLayout.WrapAllRows)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setContentsMargins(0, 6, 0, 0)
        form.setVerticalSpacing(8)

        def combo(items, current, editable=False):
            box = QComboBox()
            box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            box.setMinimumContentsLength(12)
            box.setEditable(editable)
            box.addItems(items)
            box.setCurrentText(current)
            return box

        def slider(low, high, value, show):
            item, label = QSlider(Qt.Horizontal), QLabel()
            item.setRange(low, high)
            item.valueChanged.connect(lambda v: i18n.set_text(label, show(v)))
            item.setValue(value)
            i18n.set_text(label, show(item.value()))
            form.addRow(label, item)
            return item

        import theme
        global i18n
        import i18n

        def section(title):
            label = QLabel(title)
            label.setObjectName("section")
            form.addRow(label)

        def preview(key, value):              # внешний вид меняется сразу
            values[key] = value
            window.restyle()
            try:
                save()
            except OSError:
                pass

        def wizard():
            import onboarding
            onboarding.show(jarvis, window)

        start = QPushButton("Мастер настройки")
        start.setObjectName("chip")
        start.clicked.connect(lambda _=False: wizard())
        form.addRow(start)

        section("ОБНОВЛЕНИЯ")
        import updater
        self.update_status = QLabel()
        self.update_button = QPushButton("Проверить обновления")
        self.update_button.setObjectName("chip")
        self.update_button.clicked.connect(
            lambda _=False: updater.check_now(window, self.update_button, self.update_status))
        form.addRow(self.update_button)
        form.addRow(self.update_status)

        section("ОФОРМЛЕНИЕ")
        look = combo(list(theme.THEMES), values["theme"])
        look.currentIndexChanged.connect(lambda _: preview("theme", i18n.original(look)))
        form.addRow("Тема", look)
        swatches = QWidget()
        row = QHBoxLayout(swatches)
        row.setContentsMargins(0, 0, 0, 0)
        for name, color in theme.ACCENTS.items():
            dot = QPushButton()
            dot.setFixedSize(28, 28)
            dot.setToolTip(name)
            dot.setCursor(Qt.PointingHandCursor)
            dot.setStyleSheet(f"QPushButton {{ background: {color}; border-radius: 14px; }}"
                              "QPushButton:hover { border: 3px solid rgba(128,128,128,180); }")
            dot.clicked.connect(lambda _=False, n=name: preview("accent", n))
            row.addWidget(dot)
        form.addRow("Акцент", swatches)
        opacity = slider(70, 100, values["opacity"], lambda v: f"Непрозрачность: {v}%")
        opacity.valueChanged.connect(lambda v: preview("opacity", v))
        height = slider(200, 520, values["chat_height"], lambda v: f"Высота чата: до {v}")
        height.valueChanged.connect(lambda v: preview("chat_height", v))
        moving = QCheckBox("Анимации (после перезапуска)")
        moving.setChecked(values["animations"])
        moving.toggled.connect(lambda v: preview("animations", v))
        form.addRow(moving)
        capture = QCheckBox("Показывать HUD на скриншотах")
        capture.setChecked(values["capture_allowed"])
        capture.toggled.connect(lambda v: self.set_capture(v, preview))
        capture_row = QWidget()
        capture_layout = QHBoxLayout(capture_row)
        capture_layout.setContentsMargins(0, 0, 0, 0)
        capture_layout.addWidget(capture)
        demo = QLabel("DEMO")
        demo.setObjectName("demo")
        demo.setToolTip("Экспериментальная функция")
        capture_layout.addWidget(demo)
        capture_layout.addStretch()
        form.addRow(capture_row)
        section("АССИСТЕНТ")
        self.autostart = QCheckBox("Запускать вместе с Windows")
        self.autostart.setChecked(values["autostart"])
        self.autostart.toggled.connect(self.set_autostart)
        form.addRow(self.autostart)
        self.name, self.city = QLineEdit(values["name"]), QLineEdit(values["city"])
        self.voice = combo(VOICES, values["voice"])
        import providers
        self.providers = providers

        def keyed(items, current):
            box = combo([], "")
            for ident, title in items.items():
                box.addItem(title, ident)
            box.setCurrentIndex(max(0, box.findData(current)))
            return box

        self.engine = keyed(ENGINES, values["engine"])
        self.provider = keyed({k: v[0] for k, v in providers.PROVIDERS.items()}, values["provider"])
        self.url = QLineEdit()
        self.text_model = combo([], "", True)
        self.refresh_button = QPushButton("Обновить список моделей")
        self.refresh_button.setObjectName("chip")
        self.refresh_button.clicked.connect(lambda _=False: self.load_models(True))
        self.models_ready.connect(self.show_models)
        self.stt_lang = keyed(STT_LANGS, values["stt_lang"])
        import fish
        self.tts = keyed(TTS, values["tts_engine"])
        self.fish_key = QLineEdit(placeholderText="оставьте пустым, чтобы не менять")
        self.fish_key.setEchoMode(QLineEdit.Password)
        self.fish_voice = QLineEdit(values["fish_voice"], placeholderText="ID голоса с fish.audio")
        self.fish_model = combo(fish.MODELS, values["fish_model"], True)
        self.model = combo(["gemini-3.8-live", "gemini-3.1-flash-live-preview"],
                           values["model"], True)
        self.wake = combo(WAKEWORDS, values["wake"])
        import system
        self.mic = combo(["По умолчанию", *system.devices(False)], values["mic"])
        self.speaker = combo(["По умолчанию", *system.devices(True)], values["speaker"])
        self.lang = combo(list(system.LANGS), values["lang"])
        for title, widget in (("Микрофон", self.mic), ("Вывод звука", self.speaker),
                              ("Язык", self.lang)):
            form.addRow(title, widget)
        self.position = combo(POSITIONS, values["position"])
        self.key = QLineEdit(placeholderText="оставьте пустым, чтобы не менять")
        self.key.setEchoMode(QLineEdit.Password)
        section("МОДЕЛЬ")
        for title, widget in (("Режим", self.engine), ("Провайдер", self.provider),
                              ("Адрес API", self.url), ("Ключ API", self.key),
                              ("Модель текста", self.text_model)):
            form.addRow(title, widget)
        form.addRow(self.refresh_button)
        form.addRow("Язык распознавания", self.stt_lang)
        for title, widget in (("Озвучка", self.tts), ("Ключ Fish Audio", self.fish_key),
                              ("Голос Fish Audio", self.fish_voice),
                              ("Модель Fish Audio", self.fish_model)):
            form.addRow(title, widget)
        for title, widget in (("Ваше имя", self.name), ("Город", self.city),
                              ("Голос", self.voice), ("Модель", self.model),
                              ("Фраза (после перезапуска)", self.wake),
                              ("Где панель", self.position)):
            form.addRow(title, widget)
        self.threshold = slider(20, 90, round(values["threshold"] * 100),
                                lambda v: f"Строгость фразы: {v / 100:.2f}")
        self.silence = slider(3, 30, round(values["silence"]), lambda v: f"Пауза: {v} с")
        self.search = QCheckBox("Поиск Google (тратит квоту)")
        self.search.setChecked(values["search"])
        self.barge = QCheckBox("Перебивать голосом (нужны наушники)")
        self.barge.setChecked(values["barge"])
        self.errors = QCheckBox("Показывать сообщения об ошибках")
        self.errors.setChecked(values["errors"])
        form.addRow(self.errors)
        form.addRow(self.search)
        form.addRow(self.barge)
        self.extra = QPlainTextEdit(values["extra"])
        self.extra.setPlaceholderText("Характер и правила: «отвечай с юмором»…")
        self.extra.setFixedHeight(70)
        form.addRow(self.extra)
        button = QPushButton("Сохранить")
        button.setObjectName("save")
        button.clicked.connect(self.commit)
        form.addRow(button)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        form.addRow(self.note)
        self.form = form
        self.engine.currentIndexChanged.connect(lambda _: (self.show_rows(), self.load_models()))
        self.key.editingFinished.connect(self.load_models)
        self.url.editingFinished.connect(self.load_models)
        self.provider.currentIndexChanged.connect(lambda _: self.pick_provider())
        self.tts.currentIndexChanged.connect(lambda _: self.show_rows())
        self.pick_provider()

    def pick_provider(self):
        name = self.provider.currentData()
        self.url.setText(values["base_urls"].get(name) or self.providers.PROVIDERS[name][1])
        self.text_model.clear()
        self.text_model.setCurrentText(values["text_models"].get(name, ""))
        self.key.clear()
        self.show_rows()
        self.load_models()

    def show_rows(self):
        text = self.engine.currentData() == "text"
        for widget in (self.provider, self.url, self.text_model, self.refresh_button,
                       self.stt_lang, self.tts):
            self.form.setRowVisible(widget, text)
        for widget in (self.fish_key, self.fish_voice, self.fish_model):
            self.form.setRowVisible(widget, text and self.tts.currentData() == "fish")
        for widget in (self.voice, self.model, self.search, self.barge):
            self.form.setRowVisible(widget, not text)

    def load_models(self, popup=False):
        if self.engine.currentData() != "text":
            return
        self.popup = popup
        name = self.provider.currentData()
        url = self.url.text().strip()
        key = self.key.text().strip() or keys.get(name)
        need = self.providers.PROVIDERS[name][2] and name != "openrouter" and not key
        hint = "Введите ключ API." if need else ""
        self.text_model.lineEdit().setPlaceholderText(i18n.tr(hint))
        if need or not url:
            i18n.set_text(self.note, hint)
            return
        i18n.set_text(self.note, "Загружаю список моделей…")

        def work():
            try:
                self.models_ready.emit(name, self.providers.list_models(url, key), "")
            except Exception as error:
                self.models_ready.emit(name, [], str(error))
        threading.Thread(target=work, daemon=True).start()

    def show_models(self, name, models, error):
        if name != self.provider.currentData():
            return                      # пока грузили, выбрали другого провайдера
        current = self.text_model.currentText()
        if models:
            self.text_model.clear()
            self.text_model.addItems(models)
            self.text_model.setCurrentText(current)
            if self.popup:
                self.text_model.showPopup()
        i18n.set_text(self.note, error or f"Моделей: {len(models)}")
        if error:                       # ошибку видно прямо в поле
            self.text_model.lineEdit().setPlaceholderText(error[:80])

    def set_capture(self, allowed, preview):
        self.window_.set_capture_visibility(allowed)
        preview("capture_allowed", allowed)

    def set_autostart(self, enabled):
        import sys
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        if getattr(sys, "frozen", False):
            command = f'"{sys.executable}"'
        else:
            command = f'"{sys.executable}" "{Path(__file__).with_name("main.py")}"'
        try:
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key_path, 0,
                                    winreg.KEY_SET_VALUE) as key:
                if enabled:
                    winreg.SetValueEx(key, "NativeHomeUse", 0, winreg.REG_SZ, command)
                else:
                    try:
                        winreg.DeleteValue(key, "NativeHomeUse")
                    except FileNotFoundError:
                        pass
            values["autostart"] = bool(enabled)
            save()
        except OSError as error:
            self.autostart.blockSignals(True)
            self.autostart.setChecked(not enabled)
            self.autostart.blockSignals(False)
            i18n.set_text(self.note, f"Не удалось изменить автозапуск: {error}")

    def commit(self):
        if i18n.original(self.position) != values["position"]:
            values.pop("pos", None)
        values.update(
            name=self.name.text().strip(), city=self.city.text().strip(),
            voice=self.voice.currentText(), model=self.model.currentText().strip(),
            errors=self.errors.isChecked(), mic=i18n.original(self.mic), speaker=i18n.original(self.speaker),
            autostart=self.autostart.isChecked(),
            lang=self.lang.currentText(), wake=self.wake.currentText(), position=i18n.original(self.position),
            threshold=self.threshold.value() / 100, silence=float(self.silence.value()),
            search=self.search.isChecked(), barge=self.barge.isChecked(),
            extra=self.extra.toPlainText().strip(),
            engine=self.engine.currentData(), provider=self.provider.currentData(),
            stt_lang=self.stt_lang.currentData(), tts_engine=self.tts.currentData(), fish_voice=self.fish_voice.text().strip(),
            fish_model=self.fish_model.currentText().strip())
        name = self.provider.currentData()
        values["text_models"] = {**values["text_models"], name: self.text_model.currentText().strip()}
        url = self.url.text().strip()
        custom = url if url != self.providers.PROVIDERS[name][1] else ""
        values["base_urls"] = {**values["base_urls"], name: custom}
        try:
            save()
        except OSError as error:
            i18n.set_text(self.note, f"Не сохранилось: {error}")
            return
        if self.fish_key.text().strip():
            keys.put("fish", self.fish_key.text().strip())
            self.fish_key.clear()
        key = self.key.text().strip()
        target = name if values["engine"] == "text" else "gemini"
        if key:
            keys.put(target, key)
            self.key.clear()
        if key and target == "gemini":
            self.jarvis.API_KEY = key
            os.environ["GEMINI_API_KEY"] = key
            self.jarvis.client = genai.Client(api_key=key, http_options={"api_version": "v1beta"})
        apply(self.jarvis)
        place(self.window_)
        i18n.set_text(self.note, "Сохранено и останется после перезапуска.")
