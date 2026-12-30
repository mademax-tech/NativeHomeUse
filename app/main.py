"""
J.A.R.V.I.S. HUD: оверлей поверх всех окон. Положи рядом с jarvis.py.
    pip install PySide6
    python jarvis_ui.py
Ctrl+Alt+J - показать / скрыть.
"""
import asyncio, ctypes, html, math, queue, sys, threading, time, winsound
from ctypes import wintypes
from types import SimpleNamespace
from pathlib import Path
from datetime import datetime

if sys.stdout is None:          # exe без консоли: логи лежат в пользовательских данных
    import os
    log_dir = Path(os.getenv("APPDATA", Path.home() / "AppData" / "Roaming")) / "NativeHomeUse"
    log_dir.mkdir(parents=True, exist_ok=True)
    sys.stdout = sys.stderr = open(log_dir / "jarvis.log",
                                   "a", encoding="utf-8", buffering=1)

import numpy as np
import psutil
import keys
keys.ensure()
import jarvis
import home
import hands
import settings
import icons
import safety
import theme
import glass
import bubbles
import widgets
import plans
import system
import i18n
import providers
import textmode
import onboarding
import updater
from PySide6.QtCore import Qt, QObject, Signal, QTimer, QRect, QRectF, QPointF, QVariantAnimation, QEasingCurve
from PySide6.QtGui import QColor, QPainter, QPen, QRadialGradient, QShortcut, QKeySequence, QIcon
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QTextBrowser, QBoxLayout, QStackedWidget,
                               QSizePolicy, QGraphicsOpacityEffect,
                               QScrollArea)

CYAN, AMBER, RED, ICE = "#8ab4ff", "#ffc46b", "#ff6b76", "#ececf1"


class Bus(QObject):
    event = Signal(str, object)


bus = Bus()
emit = bus.event.emit
wake, stop, muted = threading.Event(), threading.Event(), threading.Event()
inbox = queue.Queue()
ui = {"level": 0.0, "typing": False, "capture_allowed": False}


def apply_capture_visibility(allowed):
    """Allow or exclude all app windows from Windows screen capture."""
    ui["capture_allowed"] = bool(allowed)
    affinity = 0 if allowed else 0x11  # WDA_NONE / WDA_EXCLUDEFROMCAPTURE
    handles = []
    for window in QApplication.topLevelWidgets():
        try:
            handle = int(window.winId())
            ctypes.windll.user32.SetWindowDisplayAffinity(handle, affinity)
            if allowed:
                handles.append(handle)
        except Exception:
            pass
    glass.set_overlay_handles(handles)


# ===================== связь с ядром =====================

def set_level(data):
    samples = np.frombuffer(data, dtype=np.int16).astype(np.float32)
    if samples.size:
        ui["level"] = min(1.0, float(np.sqrt(np.mean(samples ** 2))) / 5000)


class Mic:
    def __init__(self, raw): self.raw = raw
    def read(self, *a, **k):
        data = self.raw.read(*a, **k)
        if muted.is_set() or ui.get("text_only") or onboarding.active.is_set():
            return bytes(len(data))
        set_level(data)
        return data


class Speaker:
    def __init__(self, raw): self.raw = raw
    def write(self, data):
        # пишем кусками, чтобы реактор пульсировал в такт голосу
        for i in range(0, len(data), 2400):
            set_level(data[i:i + 2400])
            self.raw.write(data[i:i + 2400])


class Session:
    def __init__(self, raw): self.raw = raw
    def __getattr__(self, name): return getattr(self.raw, name)
    async def receive(self):
        async for response in self.raw.receive():
            content = response.server_content
            if content:
                for who, part in (("ВЫ", content.input_transcription),
                                  ("ДЖАРВИС", content.output_transcription)):
                    if part and part.text:
                        emit("say", (who, part.text))
                        if who == "ВЫ":
                            ui["answer"] = ui.get("answer", "") + part.text
                if content.turn_complete:
                    ui["speak"] = ""
                    emit("turn", None)
            yield response


class UIDialog(jarvis.Dialog):
    def __init__(self, session, mic, speaker, vad, pool):
        super().__init__(Session(session), Mic(mic), Speaker(speaker), vad, pool)
        stop.clear()
        if onboarding.active.is_set():
            stop.set()
        ui["in_dialog"] = True

    async def watchdog(self):
        base = asyncio.create_task(super().watchdog())
        try:
            while not base.done() and not stop.is_set():
                if not inbox.empty():
                    text = inbox.get()
                    jarvis.state.user_turn += 1
                    self.weather_card_requested = False
                    self.awaiting_reply = True
                    await self.session.send_realtime_input(text=text)
                    self.touch()
                await hands.feed(self.session)
                if ui["typing"]:
                    self.touch()
                state = ("speak" if self.speaking() else
                         "think" if self.tool_running or self.model_busy or self.awaiting_reply
                         else "listen")
                if ui.get("text_only") and state == "listen":
                    state = "idle"
                emit("state", state)
                await asyncio.sleep(0.1)
        finally:
            base.cancel()


def wait_for_wakeword(audio, model):
    ui["in_dialog"] = False
    emit("state", "idle")
    while True:
        while onboarding.active.is_set():          # мастер открыт: микрофон свободен
            time.sleep(0.1)
        model.reset()
        mic = jarvis.open_microphone(audio, jarvis.WAKE_CHUNK)
        try:
            while not onboarding.active.is_set() and not wake.is_set() and inbox.empty():
                raw = mic.read(jarvis.WAKE_CHUNK, exception_on_overflow=False)
                if muted.is_set():
                    continue
                score = model.predict(np.frombuffer(raw, dtype=np.int16))
                if score.get(jarvis.WAKEWORD_NAME, 0) >= jarvis.WAKEWORD_THRESHOLD:
                    break
        finally:
            mic.stop_stream()
            mic.close()
        if not onboarding.active.is_set():
            break
    ui["text_only"] = not inbox.empty() and not wake.is_set()
    wake.clear()
    emit("show", None)
    emit("state", "think")


def say_locally(text):
    def work():
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        try:
            win32com.client.Dispatch("SAPI.SpVoice").Speak(text)
        finally:
            pythoncom.CoUninitialize()
    threading.Thread(target=work, daemon=True).start()


def chime():
    threading.Thread(target=lambda: [winsound.Beep(f, 180) for f in (880, 1175, 1568)],
                     daemon=True).start()


original_run_live = jarvis.run_live


def run_text(audio, vad):
    mic = jarvis.open_microphone(audio, textmode.CHUNK)
    stop.clear()
    ui["in_dialog"] = True
    host = SimpleNamespace(emit=emit, inbox=inbox, stop=stop, ui=ui, feed=hands.feed,
                           speaker=lambda: Speaker(jarvis.open_speaker(audio)))
    try:
        textmode.Chat(jarvis, host).run(Mic(mic), vad)
    finally:
        mic.close()


async def run_live(client, audio, vad, tool_pool):
    try:
        if settings.values.get("engine", "live") == "text":
            await asyncio.to_thread(run_text, audio, vad)
        elif providers.missing():
            raise providers.Problem(providers.missing())
        else:
            await original_run_live(client, audio, vad, tool_pool)
    except Exception as error:
        if ui.get("speak"):                       # Gemini недоступен: читает Windows
            say_locally(ui.pop("speak"))
        if settings.values.get("errors", True):
            emit("card", ("СБОЙ СВЯЗИ", system.explain(error)))
        while not inbox.empty():  # иначе напечатанная команда вызовет цикл переподключений
            inbox.get()
        raise


def timer_done(timer_id, text):
    with jarvis.timers_lock:
        jarvis.timers.pop(timer_id, None)
    emit("alert", ("ТАЙМЕР ЗАВЕРШЁН", text))


def sky(code):
    for limit, icon, name in ((0, "☀", "ясно"), (3, "⛅", "облачно"), (48, "≋", "туман"),
                              (67, "☂", "дождь"), (77, "❄", "снег"), (82, "☂", "ливень"),
                              (86, "❄", "снегопад"), (99, "⚡", "гроза")):
        if code <= limit:
            return icon, name
    return "•", ""


def get_weather(city: str):
    places = jarvis._get_json("https://geocoding-api.open-meteo.com/v1/search",
                              {"name": city, "count": 1, "language": "ru"}).get("results")
    if not places:
        return f"Город {city} не найден."
    place = places[0]
    data = jarvis._get_json("https://api.open-meteo.com/v1/forecast", {
        "latitude": place["latitude"], "longitude": place["longitude"],
        "current": "temperature_2m,apparent_temperature,wind_speed_10m,weather_code",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "wind_speed_unit": "ms", "forecast_days": 4, "timezone": "auto"})
    now, day = data["current"], data["daily"]
    icon, name = sky(now["weather_code"])
    rows = []
    for i, date in enumerate(day["time"]):
        rows.append(f"{date[8:]}.{date[5:7]}   {sky(day['weather_code'][i])[0]}   "
                    f"{day['temperature_2m_min'][i]:.0f}° … {day['temperature_2m_max'][i]:.0f}°   "
                    f"☂ {day['precipitation_probability_max'][i]}%")
    big = f"{icon}  {now['temperature_2m']:.0f}°"
    info = (f"{name}, ощущается {now['apparent_temperature']:.0f}°, "
            f"ветер {now['wind_speed_10m']} м/с")
    emit("weather", (place["name"].upper(), big, info + "\n\n" + "\n".join(rows)))
    return f"{place['name']}: {big}, {info}. Прогноз: {'; '.join(rows)}. Виджет уже на экране."


def show_card(title: str, text: str):
    emit("card", (title.upper(), text))
    return "Карточка на экране."


def show_system_widget():
    emit("system", None)
    return "Монитор системы на экране."


def close_widgets():
    emit("clear", None)
    return "Виджеты убраны."


def hide_window():
    emit("hide", None)
    return "Окно спрятано."


def show_window():
    emit("reveal", None)
    return "Окно на экране."


jarvis.register(hide_window, "Прячет твоё окно (HUD). Для команд «спрячься», «скройся», «убери окно».")
jarvis.register(show_window, "Показывает твоё окно (HUD). Для команд «покажись», «вернись на экран».")
jarvis.register(show_card, "Выводит на экран карточку: списки, инструкции, код, справки.",
                {"title": (jarvis.STRING, "Заголовок"), "text": (jarvis.STRING, "Текст")})
jarvis.register(show_system_widget, "Показывает живой монитор процессора и памяти.")
jarvis.register(close_widgets, "Убирает все виджеты с экрана.")
jarvis.TOOLS["get_weather"] = get_weather
jarvis.SYSTEM_PROMPT += ("\nУ тебя есть экранный HUD. Длинное и наглядное выводи через show_card, "
                         "а голосом отвечай коротко.\n")
hands.install(jarvis, emit)
home.install(jarvis, emit)
safety.install(jarvis, ui)
widgets.install(jarvis, emit)
plans.install(jarvis, lambda title, text: emit("alert", (title, text)))
system.install(jarvis)
jarvis.wait_for_wakeword = wait_for_wakeword
jarvis.Dialog = UIDialog
jarvis.run_live = run_live
jarvis._timer_done = timer_done
jarvis.SILENCE_TIMEOUT = 8.0
jarvis.winsound = SimpleNamespace(
    Beep=lambda tone, ms: None if ui.get("text_only") else winsound.Beep(tone, ms))


# ===================== интерфейс =====================

class Panel(QWidget):
    def __init__(self, title, closable=True):
        super().__init__()
        self.born = time.monotonic()
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(24, 20, 24, 22)
        self.box.setSpacing(10)
        head = QHBoxLayout()
        self.title = QLabel()
        i18n.set_text(self.title, title)
        self.title.setObjectName("title")
        head.addWidget(self.title, 1)
        self.head = head
        if closable:
            self.button("✕", self.deleteLater)
        self.box.addLayout(head)

    def button(self, text, action):
        b = QPushButton()
        i18n.set_text(b, text)
        b.clicked.connect(lambda: action())
        self.head.addWidget(b)
        return b

    def label(self, text="", name=""):
        item = QLabel()
        i18n.set_text(item, text)
        item.setTextFormat(Qt.PlainText)
        item.setWordWrap(True)
        item.setObjectName(name)
        self.box.addWidget(item)
        return item

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        card = QRectF(self.rect()).adjusted(8, 8, -8, -8)
        p.setPen(Qt.NoPen)
        for spread in range(7, 0, -1):          # мягкая тень
            p.setBrush(QColor(0, 0, 0, 9))
            p.drawRoundedRect(card.adjusted(-spread, -spread + 2, spread, spread + 2),
                              22 + spread, 22 + spread)
        if theme.is_glass():
            glass.paint(self, p, card, 26)
            return
        p.setBrush(theme.card())
        p.setPen(QPen(theme.line(), 1))
        p.drawRoundedRect(card, 22, 22)


class Reactor(QWidget):
    """Небольшой светящийся шар: показывает состояние и громкость."""
    clicked = Signal()

    def __init__(self):
        super().__init__()
        self.setFixedSize(44, 44)
        self.setCursor(Qt.PointingHandCursor)
        self.state, self.angle, self.level = "idle", 0.0, 0.0

    def mousePressEvent(self, _):
        self.clicked.emit()

    def paintEvent(self, _):
        self.angle += {"idle": .5, "listen": 1, "think": 4.5, "speak": 1.5}[self.state]
        self.level += (ui["level"] - self.level) * .3
        ui["level"] *= .9
        color = QColor(RED if muted.is_set() else
                       {"think": AMBER, "speak": "#b79cff", "idle": "#8a8f9c"}.get(self.state, theme.accent()))
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        center = QPointF(22, 22)
        radius = (14 if self.underMouse() else 12) + 7 * self.level + .8 * math.sin(math.radians(self.angle * 3))
        glow = QRadialGradient(center, 22)
        color.setAlpha(110)
        glow.setColorAt(0, color)
        color.setAlpha(0)
        glow.setColorAt(1, color)
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(center, 22, 22)
        color.setAlpha(255)
        ball = QRadialGradient(QPointF(18, 17), radius * 1.7)
        ball.setColorAt(0, color.lighter(170))
        ball.setColorAt(1, color)
        p.setBrush(ball)
        p.drawEllipse(center, radius, radius)
        if self.state == "think":
            p.setPen(QPen(color, 2, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(2, 2, 40, 40), int(-self.angle * 16), 100 * 16)


class Mini(QWidget):
    """Свёрнутый режим: кружок с шариком и стрелкой «раскрыть»."""
    def __init__(self, hud):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(76, 76)
        self.hud, self.drag = hud, None
        no_transitions(self)
        self.orb = Reactor()
        self.orb.setParent(self)
        self.orb.move(16, 12)
        self.orb.clicked.connect(hud.activate)     # клик по шарику: говорить / стоп
        arrow = QPushButton(self)
        arrow.setIcon(icons.icon("down"))
        arrow.setToolTip("Раскрыть")
        arrow.setGeometry(24, 54, 28, 18)
        arrow.setStyleSheet("padding: 0;")
        arrow.clicked.connect(lambda: hud.show())
        apply_capture_visibility(ui["capture_allowed"])

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(theme.line(), 1))
        p.setBrush(theme.card())
        if theme.is_glass():
            glass.paint(self, p, QRectF(2, 2, 72, 72), 36)
        else:
            p.drawEllipse(QRectF(2, 2, 72, 72))

    def mousePressEvent(self, e):
        self.drag = e.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, e):
        if self.drag is not None:
            self.move(e.globalPosition().toPoint() - self.drag)

    def mouseReleaseEvent(self, _):
        self.drag = None


HANDOFF = 40        # мс, за которые новое окно успевает нарисоваться до исчезновения старого


def no_transitions(window):
    """Выключает собственную анимацию появления окон в Windows."""
    value = ctypes.c_int(1)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(int(window.winId()), 3, ctypes.byref(value), 4)


class Morph(QWidget):
    """Плавное превращение панели в кружок и обратно."""
    def __init__(self, picture, start, end, opening, done, circle):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground)
        area = QApplication.primaryScreen().geometry()
        self.setGeometry(area)
        apply_capture_visibility(ui["capture_allowed"])
        self.picture, self.opening, self.t = picture, opening, 0.0
        self.circle = circle
        no_transitions(self)
        self.a, self.b = start, end
        self.anim = QVariantAnimation(self, duration=320 if settings.values["animations"] else 1, startValue=0.0, endValue=1.0,
                                      easingCurve=QEasingCurve.InOutCubic)
        self.anim.valueChanged.connect(self.step)
        self.anim.finished.connect(done)
        self.show()
        self.repaint()
        QTimer.singleShot(HANDOFF, self.anim.start)

    def step(self, value):
        self.t = value
        self.update()

    def paintEvent(self, _):
        t, a, b = self.t, self.a, self.b
        mix = lambda x, y: x + (y - x) * t
        box = QRectF(mix(a.x(), b.x()), mix(a.y(), b.y()),
                     mix(a.width(), b.width()), mix(a.height(), b.height()))
        radius = mix(36, 22) if self.opening else mix(22, 36)
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        box.translate(-QPointF(self.mapToGlobal(self.rect().topLeft())))
        p.setPen(QPen(theme.line(), 1))
        p.setBrush(theme.card())
        if theme.is_glass():
            glass.paint(self, p, box, radius)
        else:
            p.drawRoundedRect(box, radius, radius)
        # содержимое проявляется при открытии и тает при сворачивании
        p.setOpacity(max(0, t * 2 - 1) if self.opening else max(0, 1 - t * 2))
        p.drawPixmap(box, self.picture, QRectF(self.picture.rect()))
        # шарик не пропадает и не появляется рывком
        p.setOpacity(max(0, 1 - t * 2) if self.opening else max(0, t * 2 - 1))
        middle = box.center()
        p.drawPixmap(QRectF(middle.x() - 38, middle.y() - 38, 76, 76), self.circle,
                     QRectF(self.circle.rect()))


class Deck(QWidget):
    """Окно виджетов: под панелью или возле кружка."""
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.box = QVBoxLayout(self)
        self.box.setSpacing(0)
        self.box.setAlignment(Qt.AlignTop)
        apply_capture_visibility(ui["capture_allowed"])


class HUD(QWidget):
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setWindowTitle("Native Home Use")
        self.setAttribute(Qt.WA_TranslucentBackground)  # пустые места пропускают клики
        screen = QApplication.primaryScreen().availableGeometry()
        settings.place(self)
        self.log, self.open_turn, self.cards, self.drag = [], False, {}, None

        self.mini = self.morph = None
        no_transitions(self)
        self.deck = Deck()
        self.layout_ = QVBoxLayout(self)
        self.layout_.setDirection(QBoxLayout.TopToBottom)    # панель сверху, виджеты под ней
        self.layout_.setSpacing(0)
        main = Panel("Загружаюсь…", closable=False)
        self.status = main.title
        self.status.setObjectName("status")
        self.reactor = Reactor()
        self.reactor.clicked.connect(self.activate)
        main.head.insertWidget(0, self.reactor)
        main.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)   # фон сжимается вместе с содержимым
        self.reactor.setToolTip("Клик: говорить или остановить. Правый клик: микрофон")
        self.reactor.setContextMenuPolicy(Qt.CustomContextMenu)
        self.reactor.customContextMenuRequested.connect(lambda _: self.toggle_mute())
        for name, tip, action in (("settings", "Настройки (Esc закрывает)", self.toggle_settings),
                                  ("mini", "Свернуть в кружок", self.collapse),
                                  ("close", "Выключить Native Home Use", QApplication.quit)):
            item = main.button("", action)
            item.setIcon(icons.icon(name))
            item.setToolTip(tip)
        QShortcut(QKeySequence("Esc"), self, self.escape)
        self.input = QLineEdit(placeholderText="Спросите что-нибудь…")
        self.input.returnPressed.connect(self.send)
        self.input.textChanged.connect(lambda t: ui.update(typing=bool(t)))
        main.box.addWidget(self.input)
        self.chips = QWidget()
        row = QHBoxLayout(self.chips)
        row.setContentsMargins(0, 0, 0, 0)
        for label, command in (("Что умеешь?", ("Коротко расскажи, что ты умеешь",
                                                 "Briefly tell me what you can do")),
                               ("Погода", ("Покажи погоду", "Show me the weather")),
                               ("Таймер 5 мин", ("Поставь таймер на 5 минут",
                                                  "Set a timer for 5 minutes")),
                               ("Система", ("Покажи монитор системы", "Show the system monitor"))):
            chip = QPushButton(label)
            chip.setObjectName("chip")
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _=False, c=command: self.quick(c))
            row.addWidget(chip)
        main.box.addWidget(self.chips)
        self.chat = bubbles.Chat()
        self.board = home.Dashboard()
        self.stack = QStackedWidget()              # выезжает вниз из-под строки ввода
        self.stack.addWidget(self.chat)
        self.house = plans.House(self.board)
        self.stack.addWidget(self.house)
        self.stack.setFixedHeight(0)
        self.board.changed.connect(self.fit)
        self.house.changed.connect(self.fit)
        self.words = QTimer(self, timeout=i18n.translate, interval=400)
        self.words.start()
        QTimer.singleShot(100, self.fit)
        main.box.addWidget(self.stack)
        self.slide = QVariantAnimation(self, duration=260 if settings.values["animations"] else 1, easingCurve=QEasingCurve.OutQuint)
        self.slide.valueChanged.connect(lambda v: (self.stack.setFixedHeight(int(v)), self.update()))
        self.tabs = QWidget()
        row = QHBoxLayout(self.tabs)
        row.setContentsMargins(0, 0, 0, 0)
        self.tab_buttons = []
        for index, text in enumerate(("Чат", "Дом")):
            button = QPushButton(text)
            button.setObjectName("tab")
            button.setCheckable(True)
            button.clicked.connect(lambda _=False, i=index: self.open_tab(i))
            row.addWidget(button)
            self.tab_buttons.append(button)
        self.select_tab(0)
        self.pane = QScrollArea()
        self.pane.setWidgetResizable(True)
        self.pane.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.pane.setWidget(settings.Pane(jarvis, self))
        self.pane.setFixedHeight(min(520, screen.height() - 240))
        self.pane.hide()
        main.box.addWidget(self.pane)
        main.box.addWidget(self.tabs)               # вкладки всегда внизу
        self.layout_.addWidget(main)
        self.layout_.addStretch()

        bus.event.connect(self.on_event)
        self.frame = QTimer(self, timeout=self.animate, interval=16)
        self.frame.start()
        self.slow = QTimer(self, timeout=self.refresh, interval=500)
        self.slow.start()
        i18n.translate()              # translate the initial UI before the first paint

    def open_home(self):
        self.show()
        self.pane.hide()
        self.tabs.show()
        settings.values["chat"] = True
        self.select_tab(1)
        self.slide_chat(self.open_height())

    def open_height(self):
        """Ровно под содержимое, но не выше предела."""
        if self.stack.currentIndex() == 1:
            return min(500, self.house.wanted())
        return min(settings.values["chat_height"], self.chat.height_needed)

    def fit(self):
        if settings.values["chat"] and self.pane.isHidden():
            self.slide_chat(self.open_height())

    def fade(self, widget):
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
        animation = QVariantAnimation(effect, duration=200, startValue=0.0, endValue=1.0)
        animation.valueChanged.connect(effect.setOpacity)
        animation.finished.connect(lambda: widget.setGraphicsEffect(None))
        animation.start()

    def select_tab(self, index):
        self.stack.setCurrentIndex(index)
        self.chips.setVisible(index == 0 and not self.log)
        for i, button in enumerate(self.tab_buttons):
            button.setChecked(i == index)

    def open_tab(self, index):
        # повторный клик по открытой вкладке сворачивает её
        closing = settings.values["chat"] and index == self.stack.currentIndex()
        self.select_tab(index)
        settings.values["chat"] = not closing
        self.slide_chat(0 if closing else self.open_height())
        if not closing:
            self.fade(self.stack.currentWidget())
            for delay in (60, 180, 350):
                QTimer.singleShot(delay, self.correct_height)

    def escape(self):
        if not self.pane.isHidden():
            self.toggle_settings()
        else:
            self.collapse()

    def panel_shot(self):
        """Снимок панели и её место на экране."""
        rect = self.layout_.itemAt(0).widget().geometry().adjusted(8, 8, -8, -8)
        return self.grab(rect), QRectF(rect.translated(self.pos()))

    def collapse(self):
        if self.morph or not self.isVisible():
            return
        if self.mini is None:
            self.mini = Mini(self)
        picture, start = self.panel_shot()
        self.mini.move(int(start.center().x()) - 38, int(start.y()))
        self.mini.orb.state = self.reactor.state
        self.anchor = (self.mini.pos(), self.pos(),
                       int(start.center().x()) - self.x(), int(start.y()) - self.y())
        end = QRectF(self.mini.x() + 2, self.mini.y() + 2, 72, 72)
        self.morph = Morph(picture, start, end, False,
                           lambda: self.hand_over(self.mini.show, self.mini), self.mini.grab())
        QTimer.singleShot(HANDOFF, self.hide)

    def show(self):
        if self.morph:
            return
        if not (self.mini and self.mini.isVisible()):
            super().show()
            return
        # панель открывается там, где сейчас кружок (но не за краем экрана)
        area = QApplication.primaryScreen().availableGeometry()
        circle, window, dx, dy = self.anchor
        if self.mini.pos() == circle:        # кружок не двигали: ровно на прежнее место
            x, y = window.x(), window.y()
        else:
            x = max(area.left(), min(self.mini.x() + 38 - dx, area.right() + 1 - self.width()))
            y = max(area.top(), min(self.mini.y() - dy, area.bottom() - 300))
        self.setGeometry(x, y, self.width(), area.bottom() - y)
        self.layout_.activate()
        picture, end = self.panel_shot()
        start = QRectF(self.mini.x() + 2, self.mini.y() + 2, 72, 72)
        settings.values["pos"] = [x, y]

        self.morph = Morph(picture, start, end, True,
                           lambda: self.hand_over(super(HUD, self).show, self), self.mini.grab())
        QTimer.singleShot(HANDOFF, self.mini.hide)

    def hand_over(self, show, window):
        """Показываем новое окно невидимым, даём нарисоваться и только потом убираем переход."""
        window.setWindowOpacity(0)
        show()
        window.repaint()

        def finish():
            window.setWindowOpacity(1)
            if self.morph:
                self.morph.close()
                self.morph = None
        QTimer.singleShot(HANDOFF, finish)

    def slide_chat(self, height):
        self.slide.stop()
        self.slide.setStartValue(self.stack.height())
        self.slide.setEndValue(height)
        self.slide.start()

    def toggle_settings(self):
        opening = self.pane.isHidden()
        self.pane.setVisible(opening)
        self.tabs.setVisible(not opening)
        self.slide_chat(0 if opening or not settings.values["chat"] else self.open_height())
        if opening:
            self.fade(self.pane)

    def render_chat(self):
        self.chips.setVisible(not self.log and self.stack.currentIndex() == 0)
        self.chat.show_log(self.log)

    def restyle(self):
        theme.apply()
        self.render_chat()
        self.board.draw()

    def widget_command(self, command):
        self.on_event("say", ("ВЫ", command))
        self.open_turn = False
        ui["text_only"], ui["answer"] = True, ""   # кнопка виджета не считается подтверждением
        inbox.put(command)

    def activate(self):
        if ui.get("text_only") and self.reactor.state not in ("think", "speak"):
            ui["text_only"] = False
            if ui.get("in_dialog"):
                return
        (wake if self.reactor.state == "idle" else stop).set()

    def toggle_mute(self):
        muted.clear() if muted.is_set() else muted.set()
        i18n.set_text(self.status, "Микрофон выключен" if muted.is_set() else "Микрофон включён")

    def pause(self):
        """Мастер настройки: прерываем разговор и прячем всё лишнее."""
        stop.set()
        wake.clear()
        while not inbox.empty():
            inbox.get()
        self.hide()
        self.deck.hide()
        if self.mini:
            self.mini.hide()

    def set_capture_visibility(self, allowed):
        ui["capture_allowed"] = bool(allowed)
        apply_capture_visibility(allowed)

    def quick(self, command):
        if command is None:
            self.on_event("system", None)
        elif command == "stop":
            stop.set()
        else:
            language = settings.values.get("lang", "Русский")
            text = command[1] if language == "English" else command[0]
            if command[0] == "Покажи погоду":
                city = settings.values["city"]
                text = (f"What's the weather in {city}?" if language == "English"
                        else f"Покажи погоду в городе {city}")
            self.input.setText(text)
            self.send()

    def send(self):
        text = self.input.text().strip()
        if text:
            self.input.clear()
            self.open_turn = False
            self.on_event("say", ("ВЫ", text))
            self.open_turn = False
            ui["text_only"] = True
            ui["answer"] = text
            inbox.put(text)

    def card(self, key, title):
        old = self.cards.get(key)
        if old:
            old.hide()
            old.deleteLater()
        panel = Panel(title)
        self.cards[key] = panel
        panel.destroyed.connect(lambda *_, k=key, p=id(panel): self.forget(k, p))
        self.deck.box.addWidget(panel)
        if not onboarding.active.is_set() and not self.isVisible() and not (self.mini and self.mini.isVisible()):
            self.mini = self.mini or Mini(self)       # всё было спрятано: показываем кружок
            self.mini.show()
        keys = list(self.cards)
        if len(keys) > 3:  # чтобы всё помещалось на экране
            self.cards.pop(keys[0]).deleteLater()
        return panel

    def forget(self, key, ident):
        if id(self.cards.get(key)) == ident:
            del self.cards[key]

    def on_event(self, kind, data):
        if onboarding.active.is_set() and kind in ("show", "reveal", "toggle", "home", "pc_toggle"):
            return
        if kind in ("act", "done"):
            self.deck.setWindowOpacity(0 if kind == "act" else 1)
        if self.mini:
            if kind == "state":
                self.mini.orb.state = data
            elif kind in ("act", "done"):          # не мешать кликам Джарвиса
                self.mini.setWindowOpacity(0 if kind == "act" else 1)
            elif kind in ("hide", "toggle") and self.mini.isVisible():
                self.mini.hide()
                if kind == "toggle":
                    self.show()
                return
        if kind == "state":
            self.reactor.state = data
            names = {"idle": "Скажите «" + jarvis.WAKEWORD_NAME.replace("_", " ").title() + "»", "listen": "Слушаю…",
                     "think": "Думаю…", "speak": "Отвечаю"}
            i18n.set_text(self.status, names[data])
        elif kind == "say":
            who, text = data
            if self.open_turn and self.log and self.log[-1][0] == who:
                self.log[-1][1] += text
            else:
                self.log = self.log[-20:] + [[who, text]]
            self.open_turn = True
            self.render_chat()
            self.fit()
        elif kind == "turn":
            self.open_turn = False
        elif kind == "partial":          # черновик распознавания в строке состояния
            if data:
                i18n.set_text(self.status, data if len(data) <= 40 else "…" + data[-39:])
        elif kind == "weather":
            city, big, info = data
            # Weather already has a dedicated HUD card; remove any generic
            # widget the model may have emitted earlier in the same answer.
            for key, old in tuple(self.cards.items()):
                if key.startswith("w:"):
                    old.hide()
                    old.deleteLater()
                    self.cards.pop(key, None)
            panel = self.card("weather", "ПОГОДА · " + city)
            panel.label(big, "big")
            panel.label(info)
        elif kind == "card":
            title, text = data
            self.card(title, title).label(text[:700])
        elif kind == "system":
            panel = self.card("system", "СИСТЕМА")
            panel.value = panel.label("…", "mono")
        elif kind == "clear":
            for panel in list(self.cards.values()):
                panel.deleteLater()
        elif kind == "show":  # само не вылезает, если его спрятали
            if not ui.get("hidden"):
                self.show()
        elif kind == "hide":
            self.hide()
        elif kind == "reveal":
            self.show()
        elif kind == "toggle":
            if self.isVisible():
                self.hide()
            else:
                self.show()
                self.activateWindow()
                self.input.setFocus()
        elif kind == "home":
            self.open_home()
        elif kind == "widget":
            title, blocks = data
            # Gemini can emit more than one widget call for a single request.
            # Keep the HUD to one visible assistant widget at a time.
            for key, panel in tuple(self.cards.items()):
                if key.startswith("w:"):
                    panel.hide()
                    panel.deleteLater()
                    self.cards.pop(key, None)
            widgets.build(self.card("w:" + title, title), blocks, self.widget_command)
        elif kind == "alert":
            title, text = data
            self.card(title, title).label(text[:400])
            if title.startswith(("Напоминание", "ТАЙМЕР")) and not onboarding.active.is_set():
                chime()
                ui["speak"], ui["answer"] = text, ""
                if not ui.get("in_dialog"):
                    ui["text_only"] = True
                inbox.put(f"Произнеси вслух напоминание одной фразой, без инструментов: «{text}»")
        elif kind == "quit":
            QApplication.quit()

    def showEvent(self, _):
        ui["hidden"] = False
        if getattr(self, "mini", None):
            self.mini.hide()

    def hideEvent(self, event):
        if not event.spontaneous():
            ui["hidden"] = True

    def place_deck(self):
        near_mini = self.mini is not None and self.mini.isVisible()
        if not self.cards or self.morph or not (near_mini or self.isVisible()):
            self.deck.hide()
            return
        area = QApplication.primaryScreen().availableGeometry()
        height = min(self.deck.sizeHint().height(), area.height())
        if near_mini:
            x, y = self.mini.x() + 38 - 270, self.mini.y() + 78
            if y + height > area.bottom():
                y = self.mini.y() - height
        else:
            panel = self.layout_.itemAt(0).widget().geometry()
            x, y = self.x(), self.y() + panel.bottom()
        x = max(area.left(), min(x, area.right() - 540))
        y = max(area.top(), min(y, area.bottom() - height))
        rect = QRect(x, y, 540, height)
        if self.deck.geometry() != rect:
            self.deck.setGeometry(rect)
        if not self.deck.isVisible():
            self.deck.show()

    def animate(self):
        self.place_deck()
        if self.mini and self.mini.isVisible():
            self.mini.orb.update()
        if self.isVisible():
            self.reactor.update()
            for panel in [*self.findChildren(Panel), *self.deck.findChildren(Panel)]:
                if time.monotonic() - panel.born < 1:
                    panel.update()

    def correct_height(self):
        """Qt уточняет размеры не сразу: перемеряем и подгоняем, если изменились."""
        if (not self.isVisible() or not self.pane.isHidden() or not settings.values["chat"]
                or self.stack.currentIndex() != 1):
            return
        self.house.updateGeometry()
        target = self.open_height()
        if self.slide.endValue() != target:
            self.slide_chat(target)

    def refresh(self):
        self.correct_height()
        def bar(value):
            n = max(0, min(20, round(value / 5)))
            return "█" * n + "░" * (20 - n)

        if "system" in self.cards:
            cpu, ram = psutil.cpu_percent(), psutil.virtual_memory().percent
            i18n.set_text(self.cards["system"].value,
                          f"CPU {bar(cpu)} {cpu:.0f}%\nRAM {bar(ram)} {ram:.0f}%")
        with jarvis.timers_lock:
            timers = dict(jarvis.timers)
        for ident, (_, end, text) in timers.items():
            key = f"timer{ident}"
            if key not in self.cards:
                # закрытый крестиком виджет не открываем заново
                if ident in getattr(self, "seen", set()):
                    continue
                self.seen = getattr(self, "seen", set()) | {ident}
                panel = self.card(key, "ТАЙМЕР · " + text[:24])
                panel.total = max(1, end - time.time())
                panel.value = panel.label("", "big")
                panel.line = panel.label("", "mono")
            panel = self.cards[key]
            left = max(0, int(end - time.time()))
            i18n.set_text(panel.value, f"{left // 3600:02}:{left % 3600 // 60:02}:{left % 60:02}")
            i18n.set_text(panel.line, bar(100 * left / panel.total))
        for key in [k for k in self.cards if k.startswith("timer")]:
            if int(key[5:]) not in timers:
                self.cards.pop(key).deleteLater()

    def mousePressEvent(self, e):
        self.drag = e.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, e):
        if self.drag is not None:
            self.move(e.globalPosition().toPoint() - self.drag)

    def mouseReleaseEvent(self, _):
        if self.drag is not None:            # запоминаем, куда перетащили панель
            settings.values["pos"] = [self.x(), self.y()]
            try:
                settings.save()
            except OSError:
                pass
        self.drag = None


def hotkey():
    user32 = ctypes.windll.user32
    if not user32.RegisterHotKey(None, 1, 0x0001 | 0x0002, ord("J")):
        return
    user32.RegisterHotKey(None, 2, 0x0001 | 0x0002, ord("K"))
    message = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
        if message.message == 0x0312:
            if not onboarding.active.is_set():
                emit("toggle" if message.wParam == 1 else "pc_toggle", None)


def core():
    try:
        jarvis.main()
        emit("quit", None)
    except Exception as error:
        emit("card", ("ОШИБКА ЗАПУСКА", system.explain(error)))


if __name__ == "__main__":
    app = QApplication.instance() or QApplication(sys.argv)
    resource_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    icon_path = resource_root / "assets" / "nativehomeuse.ico"
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))
    app.setQuitOnLastWindowClosed(False)
    guard = i18n.NoWheel()
    app.installEventFilter(guard)
    settings.install(jarvis)
    theme.apply()
    if theme.is_glass():
        glass.prime()
    hud = HUD()
    ghost = hands.Ghost(hud)
    hud.set_capture_visibility(settings.values.get("capture_allowed", False))
    hud.show()
    bus.event.connect(ghost.on_event)
    if providers.missing() or not settings.values.get("wizard_done"):  # первый запуск: не требуем ключ, а открываем настройки
        hud.toggle_settings()
        onboarding.show(jarvis, hud)
    threading.Thread(target=hotkey, daemon=True).start()
    threading.Thread(target=core, daemon=True).start()
    updater.start(hud)
    sys.exit(app.exec())
