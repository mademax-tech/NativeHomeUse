"""Вкладка «Дом»: устройства, сценарии и расписание с напоминаниями."""
import json, threading, winsound
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTime, QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QScrollArea, QSizePolicy, QStackedWidget, QTimeEdit,
                               QVBoxLayout, QWidget)
import home
import icons
import store
from paths import user_file
import theme
import i18n

PATH = user_file("plans.json", Path(__file__).with_name("plans.json"))
data = {"scenes": {}, "schedule": []}
data.update(store.read_json(PATH))
notify = print


def save():
    store.write_json(PATH, data)


def run_scenario(name: str):
    key = next((k for k in data["scenes"] if k.lower() == name.lower().strip()), None)
    if not key:
        return "Нет такого сценария. Есть: " + (", ".join(data["scenes"]) or "ни одного")
    errors = []
    for step in data["scenes"][key]:
        result = home.device_command(step["device"], step["command"])
        if not result.startswith("Отправлено"):
            errors.append(result.split("\\n")[0])
    return "Не всё выполнено: " + "; ".join(errors) if errors else f"Сценарий «{key}» запущен."


def create_scenario(name: str, steps: str):
    try:
        items = [{"device": str(s["device"]), "command": str(s["command"])}
                 for s in json.loads(steps)][:20]
    except (ValueError, KeyError, TypeError):
        return "steps: JSON-массив объектов с полями device и command."
    for step in items:
        device = next((d for d in home.data["devices"] if d["name"] == step["device"]), None)
        if not device or not home.pick(device, step["command"]):
            return f"Нет такого устройства или команды: {step}. Ничего не сохранено."
    if not name.strip() or not items:
        return "Нужны название и хотя бы один шаг."
    data["scenes"][name.strip()] = items
    save()
    return f"Сценарий «{name}» сохранён."


def add_schedule(time: str, text: str = "", scenario: str = "", daily: bool = False):
    try:
        clock = datetime.strptime(time.strip(), "%H:%M").strftime("%H:%M")
    except ValueError:
        return "Время нужно в виде ЧЧ:ММ."
    if scenario and scenario not in data["scenes"]:
        return "Нет такого сценария."
    if not (text or scenario):
        return "Нужен текст напоминания или сценарий."
    now = datetime.now()
    data["schedule"].append({"time": clock, "text": text, "scenario": scenario, "daily": bool(daily),
                             # если время сегодня уже прошло, сработает завтра
                             "last": now.strftime("%Y-%m-%d") if clock <= now.strftime("%H:%M") else ""})
    save()
    return f"Запланировано на {clock}."


def describe(item):
    what = item["text"] or f"сценарий «{item['scenario']}»"
    return f"{item['time']}  {what}" + ("  · ежедневно" if item["daily"] else "")


def list_plans():
    return (f"Сценарии: {', '.join(data['scenes']) or 'нет'}. Расписание: "
            + ("; ".join(f"№{i} {describe(x)}" for i, x in enumerate(data["schedule"])) or "пусто"))


def delete_plan(number: int = -1, scenario: str = ""):
    if scenario and data["scenes"].pop(scenario, None) is not None:
        data["schedule"] = [x for x in data["schedule"] if x["scenario"] != scenario]
    elif 0 <= number < len(data["schedule"]):
        data["schedule"].pop(number)
    else:
        return "Не нашёл, что удалить. " + list_plans()
    save()
    return "Удалено."


def tick():
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    for item in list(data["schedule"]):
        hours, minutes = map(int, item["time"].split(":"))
        late = (now.hour - hours) * 60 + now.minute - minutes
        if item["last"] == today or late < 0:
            continue
        item["last"] = today
        if not item["daily"]:
            data["schedule"].remove(item)
        save()
        missed = " (пропущено)" if late > 2 else ""     # старые действия не запускаем
        notify("Напоминание" + missed, describe(item))
        if item["scenario"] and not missed:
            threading.Thread(target=lambda n=item["scenario"]: notify("Сценарий", run_scenario(n)),
                             daemon=True).start()


def push(text, action, name="", icon="", tip=""):
    button = QPushButton()
    i18n.set_text(button, text)
    button.setObjectName(name)
    button.setCursor(Qt.PointingHandCursor)
    button.setToolTip(tip)
    if icon:
        button.setIcon(icons.icon(icon, "#111111" if name == "main" else "#8a8d99"))
    button.clicked.connect(lambda _=False: action())
    return button


def label(text, name=""):
    item = QLabel()
    i18n.set_text(item, text)
    item.setTextFormat(Qt.PlainText)
    item.setObjectName(name)
    return item


SCENE_ICONS = ["scene", "film", "moon", "sun", "home", "music", "game", "coffee"]


class House(QStackedWidget):
    """Три раздела; создание открывается отдельным экраном."""
    changed = Signal()

    def __init__(self, devices):
        super().__init__()
        self.devices, self.steps, self.picture = devices, [], "scene"
        root = QWidget()
        box = QVBoxLayout(root)
        box.setContentsMargins(0, 0, 0, 0)
        bar = QFrame()
        bar.setObjectName("seg")
        row = QHBoxLayout(bar)
        row.setContentsMargins(4, 4, 4, 4)
        self.tabs = []
        for i, (title, icon) in enumerate((("Устройства", "media_player"), ("Сценарии", "scene"),
                                           ("Расписание", "clock"))):
            tab = push(title, lambda n=i: self.go(n), "seg", icon)
            tab.setCheckable(True)
            row.addWidget(tab)
            self.tabs.append(tab)
        box.addWidget(bar)
        self.pages = QStackedWidget()
        box.addWidget(self.pages)
        self.note = label("", "sub")
        self.note.setWordWrap(True)
        self.note.hide()
        box.addWidget(self.note)
        self.addWidget(root)

        self.pages.addWidget(devices)
        self.scene_list = self.list_page("Новый сценарий", self.new_scene)
        self.plan_list = self.list_page("Новое напоминание", self.new_plan)

        v = self.editor("Сценарий", 1)                      # экран 1: редактор сценария
        self.name = QLineEdit(placeholderText="Название, например «Кино»")
        v.addWidget(self.name)
        row = QHBoxLayout()
        self.pictures = {}
        for icon in SCENE_ICONS:
            item = push("", lambda n=icon: self.choose(n), "seg", icon)
            item.setCheckable(True)
            row.addWidget(item)
            self.pictures[icon] = item
        v.addLayout(row)
        v.addWidget(label("ЧТО СДЕЛАТЬ", "section"))
        row = QHBoxLayout()
        self.device, self.command = QComboBox(), QComboBox()
        for combo in (self.device, self.command):
            combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(8)
            row.addWidget(combo, 1)
        self.device.currentTextChanged.connect(self.fill_commands)
        row.addWidget(push("", self.add_step, "chip", "plus", "Добавить шаг"))
        v.addLayout(row)
        self.draft = QVBoxLayout()
        v.addLayout(self.draft)
        v.addStretch()
        v.addWidget(push("Сохранить сценарий", self.save_scene, "main"))

        v = self.editor("Напоминание", 2)                   # экран 2: напоминание
        self.time = QTimeEdit()
        self.time.setDisplayFormat("HH:mm")
        self.text = QLineEdit(placeholderText="О чём напомнить")
        self.scene = QComboBox()
        self.daily = QCheckBox("Каждый день")
        for widget in (label("КОГДА", "section"), self.time, label("ЧТО", "section"), self.text,
                       self.scene, self.daily):
            v.addWidget(widget)
        v.addStretch()
        v.addWidget(push("Запланировать", self.plan, "main", "clock"))

        for stack in (self, self.pages, devices):
            stack.currentChanged.connect(lambda _, st=stack: self.only_current(st))
            self.only_current(stack)
        self.go(0)
        self.timer = QTimer(self, timeout=tick, interval=10000)
        self.timer.start()

    def list_page(self, title, action):
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(push(title, action, "main", "plus"))
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        cards = QVBoxLayout(content)
        cards.setContentsMargins(0, 0, 0, 0)
        cards.setAlignment(Qt.AlignTop)
        area.setWidget(content)
        outer.addWidget(area)
        self.pages.addWidget(page)
        page.add_button, page.cards = outer.itemAt(0).widget(), cards
        return cards

    def editor(self, title, back):
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.addWidget(push("", lambda: self.go(back), "chip", "back", "Назад"))
        row.addWidget(label(title, "name"), 1)
        box.addLayout(row)
        self.addWidget(page)
        return box

    def clear(self, layout):
        while layout.count():
            widget = layout.takeAt(0).widget()
            if widget:
                widget.hide()
                widget.deleteLater()

    def card(self, layout, icon, title, subtitle, actions):
        frame = QFrame()
        frame.setObjectName("card")
        frame.setFixedHeight(66)
        row = QHBoxLayout(frame)
        picture = QLabel()
        picture.setPixmap(icons.pixmap(icon, theme.accent(), 24))
        row.addWidget(picture)
        names = QVBoxLayout()
        names.addWidget(label(title[:36], "name"))
        names.addWidget(label(subtitle, "sub"))
        row.addLayout(names, 1)
        for glyph, tip, action in actions:
            row.addWidget(push("", action, "chip", glyph, tip))
        layout.addWidget(frame)

    def empty(self, layout, text):
        item = label(text, "sub")
        item.setAlignment(Qt.AlignCenter)
        item.setWordWrap(True)
        item.setFixedHeight(48)
        layout.addWidget(item)

    def reload(self):
        self.clear(self.scene_list)
        for name, steps in data["scenes"].items():
            self.card(self.scene_list, data.get("icons", {}).get(name, "scene"), name,
                      f"Шагов: {len(steps)}",
                      [("play", "Запустить", lambda n=name: self.start(n)),
                       ("edit", "Изменить", lambda n=name: self.new_scene(n)),
                       ("trash", "Удалить", lambda n=name: self.drop(scenario=n))])
        if not data["scenes"]:
            self.empty(self.scene_list, "Сценариев пока нет.\nОдна фраза — несколько действий.")
        self.clear(self.plan_list)
        for i, item in enumerate(data["schedule"]):
            self.card(self.plan_list, "clock", item["time"] + "  " + (item["text"] or item["scenario"]),
                      "Каждый день" if item["daily"] else "Один раз",
                      [("trash", "Удалить", lambda n=i: self.drop(n))])
        if not data["schedule"]:
            self.empty(self.plan_list, "Здесь появятся напоминания и запуски по времени.")

    def say(self, text):
        i18n.set_text(self.note, text)
        self.note.setVisible(bool(text))

    def go(self, index):
        self.setCurrentIndex(0)
        self.pages.setCurrentIndex(index)
        for i, tab in enumerate(self.tabs):
            tab.setChecked(i == index)
        self.say("")
        self.reload()
        self.refit()

    def start(self, name):
        self.say("Запускаю…")
        threading.Thread(target=lambda: notify("Сценарий", run_scenario(name)), daemon=True).start()

    def drop(self, number=-1, scenario=""):
        delete_plan(number, scenario)
        self.reload()
        self.refit()

    def choose(self, icon):
        self.picture = icon
        for key, button in self.pictures.items():
            button.setChecked(key == icon)

    def new_scene(self, name=""):
        self.steps = [dict(s) for s in data["scenes"].get(name, [])]
        self.original = name
        self.name.setText(name)
        self.choose(data.get("icons", {}).get(name, "scene"))
        self.device.clear()
        self.device.addItems([d["name"] for d in home.data["devices"]])
        self.draw_steps()
        self.setCurrentIndex(1)
        self.refit()

    def new_plan(self):
        self.time.setTime(QTime.currentTime().addSecs(3600))
        self.text.clear()
        self.scene.clear()
        self.scene.addItems(["Только напомнить", *data["scenes"]])
        self.setCurrentIndex(2)
        self.refit()

    def fill_commands(self, name):
        self.command.clear()
        for device in home.data["devices"]:
            if device["name"] == name:
                for key, info in device.get("commands", {}).items():
                    self.command.addItem(info["label"], key)

    def add_step(self):
        if self.command.currentData():
            self.steps.append({"device": self.device.currentText(),
                               "command": self.command.currentData()})
            self.draw_steps()

    def remove_step(self, index):
        self.steps.pop(index)
        self.draw_steps()

    def draw_steps(self):
        self.clear(self.draft)
        for i, step in enumerate(self.steps):
            device = next((d for d in home.data["devices"] if d["name"] == step["device"]), {})
            info = device.get("commands", {}).get(home.pick(device, step["command"]), {})
            self.card(self.draft, device.get("id", "switch.x").split(".")[0], step["device"],
                      info.get("label", step["command"]),
                      [("trash", "Убрать шаг", lambda n=i: self.remove_step(n))])
        if not self.steps:
            self.empty(self.draft, "Выберите устройство и действие, затем нажмите «+»."
                       if home.data["devices"] else "Сначала добавьте устройства.")

    def save_scene(self):
        name = self.name.text().strip()
        result = create_scenario(name, json.dumps(self.steps))
        if result.endswith("сохранён."):
            if self.original and self.original != name:       # переименовали
                data["scenes"].pop(self.original, None)
                for item in data["schedule"]:
                    if item["scenario"] == self.original:
                        item["scenario"] = name
            data.setdefault("icons", {})[name] = self.picture
            save()
            self.go(1)
        else:
            self.clear(self.draft)
            self.empty(self.draft, result)

    def plan(self):
        scene = self.scene.currentText() if self.scene.currentIndex() else ""
        result = add_schedule(self.time.time().toString("HH:mm"), self.text.text().strip(), scene,
                              self.daily.isChecked())
        if result.startswith("Запланировано"):
            self.go(2)
        else:
            i18n.set_hint(self.text, result)

    def showEvent(self, event):
        super().showEvent(event)
        self.refit()              # при первом открытии размеры известны только после показа

    def only_current(self, stack):
        for i in range(stack.count()):
            vertical = QSizePolicy.Preferred if i == stack.currentIndex() else QSizePolicy.Ignored
            stack.widget(i).setSizePolicy(QSizePolicy.Preferred, vertical)
        self.refit()

    def refit(self):
        QTimer.singleShot(30, self.changed.emit)      # после того как Qt разложит виджеты

    def wanted(self):
        """Ровно столько, сколько занимает то, что сейчас на экране."""
        def height(layout):
            return layout.sizeHint().height()

        if self.currentIndex():
            return min(500, height(self.currentWidget().layout()))
        bar = self.tabs[0].parentWidget().sizeHint().height() + 8
        note = self.note.sizeHint().height() + 8 if not self.note.isHidden() else 0
        if self.pages.currentIndex():
            page = self.pages.currentWidget()
            body = page.add_button.sizeHint().height() + 8 + height(page.cards)
        elif self.devices.currentIndex() == 0:
            top = self.devices.widget(0).layout()
            body = top.itemAt(0).sizeHint().height() + 8 + height(self.devices.cards)
            if not self.devices.note.isHidden():
                body += self.devices.note.sizeHint().height() + 8
        elif self.devices.currentIndex() == 3:
            body = height(self.devices.currentWidget().layout())
        else:
            body = 420                                  # длинные списки с прокруткой
        return min(500, bar + note + body)


def install(jarvis, send):
    global notify
    notify = send
    S, I, B = jarvis.STRING, jarvis.INTEGER, __import__("google.genai").genai.types.Type.BOOLEAN
    jarvis.register(run_scenario, "Запускает сценарий умного дома.", {"name": (S, "Название")})
    jarvis.register(create_scenario, "Создаёт сценарий из команд устройств.",
                    {"name": (S, "Название"), "steps": (S, "JSON [{device, command}]")})
    jarvis.register(add_schedule, "Напоминание или запуск сценария по времени.",
                    {"time": (S, "ЧЧ:ММ"), "text": (S, "Напоминание"), "scenario": (S, "Сценарий"),
                     "daily": (B, "каждый день")}, optional=("text", "scenario", "daily"))
    jarvis.register(list_plans, "Список сценариев и расписания.")
    jarvis.register(delete_plan, "Удаляет пункт расписания по номеру или сценарий по названию. "
                    "Только по прямой просьбе.", {"number": (I, "Номер"), "scenario": (S, "Название")},
                    optional=("number", "scenario"))
