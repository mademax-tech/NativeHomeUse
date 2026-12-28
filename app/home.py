"""Умный дом: вкладка устройств и управление Home Assistant всеми их командами."""
import ipaddress, json, threading, urllib.request
from urllib.parse import urlparse
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QScrollArea, QStackedWidget,
                               QVBoxLayout, QWidget)
import keys
import icons
import store
import theme
from paths import user_file
import i18n

PATH = user_file("home.json", Path(__file__).with_name("home.json"))
ICONS = {"light": "💡", "switch": "🔌", "fan": "🌀", "cover": "🪟", "climate": "🌡",
         "media_player": "📺", "scene": "🎬", "script": "🎬", "input_boolean": "🔘",
         "vacuum": "🤖"}                        # замки и сигнализацию не трогаем
RU = {"turn_on": "Включить", "turn_off": "Выключить", "toggle": "Переключить",
      "media_play": "Воспроизвести", "media_pause": "Пауза", "media_stop": "Стоп",
      "media_play_pause": "Пауза / продолжить", "media_next_track": "Следующее",
      "media_previous_track": "Предыдущее", "media_seek": "Перемотка",
      "volume_up": "Громче", "volume_down": "Тише", "volume_set": "Задать громкость",
      "volume_mute": "Без звука", "select_source": "Выбрать приложение / источник",
      "select_sound_mode": "Режим звука", "play_media": "Запустить медиа",
      "shuffle_set": "Перемешивание", "repeat_set": "Повтор",
      "open_cover": "Открыть", "close_cover": "Закрыть", "stop_cover": "Остановить",
      "set_cover_position": "Положение", "set_temperature": "Температура",
      "set_hvac_mode": "Режим климата", "set_fan_mode": "Режим вентилятора",
      "set_percentage": "Скорость", "start": "Начать уборку", "return_to_base": "На базу",
      "pause": "Пауза", "stop": "Стоп", "send_command": "Кнопки пульта"}
data = {"url": "http://homeassistant.local:8123", "devices": []}
data.update(store.read_json(PATH))

def save():
    store.write_json(PATH, data)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):      # токен не должен уйти на другой адрес
        return None


def check_url(url):
    """Без шифрования разрешаем только домашнюю сеть."""
    parsed = urlparse(url)
    host = parsed.hostname or ""
    if parsed.scheme == "https" and host:
        return
    try:
        local = ipaddress.ip_address(host).is_private
    except ValueError:
        local = host.endswith((".local", ".lan", ".home.arpa")) or (host and "." not in host)
    if parsed.scheme != "http" or not local:
        raise RuntimeError("Для адреса вне домашней сети нужен https://")


def api(path, body=None):
    check_url(data["url"])
    token = keys.get("ha")
    if not token:
        raise RuntimeError("Не задан токен Home Assistant")
    request = urllib.request.Request(
        data["url"].rstrip("/") + "/api/" + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    with urllib.request.build_opener(NoRedirect).open(request, timeout=6) as response:
        return json.load(response)


def catalog(entity, states):
    """Все команды, которые Home Assistant поддерживает именно для этого устройства."""
    domain, object_id = entity.split(".", 1)
    features = states[entity]["attributes"].get("supported_features", 0)
    services = {d["domain"]: d["services"] for d in api("services")}
    found = {}
    for service, info in services.get(domain, {}).items():
        rules = (info.get("target") or {}).get("entity") or []
        masks = [m for r in (rules if isinstance(rules, list) else [rules])
                 for m in r.get("supported_features", [])]
        if masks and not any(features & m == m for m in masks):
            continue                       # устройство этого не умеет
        fields = []
        for key, field in (info.get("fields") or {}).items():
            fields += list(field.get("fields", {})) or [key]   # раскрываем группы полей
        found[f"{domain}.{service}"] = {"label": RU.get(service, info.get("name") or service),
                                        "fields": fields}
    if domain == "media_player" and f"remote.{object_id}" in states:     # пульт Apple TV
        found["remote.send_command"] = {"label": "Кнопки пульта", "fields": ["command"]}
    return found


def run(device, command, params=None):
    domain, service = command.split(".", 1)
    entity = device["id"]
    if domain == "remote":
        entity = "remote." + entity.split(".", 1)[1]
    api(f"services/{domain}/{service}", {**(params or {}), "entity_id": entity})


def pick(device, action):
    """Находит команду устройства по короткому имени: turn_on, media_pause и т. п."""
    for command in device.get("commands", {}):
        if command.split(".", 1)[1] == action or command == action:
            return command


def summary(states=None):
    lines = []
    for d in data["devices"]:
        commands = "; ".join(f"{c.split('.', 1)[1]}({', '.join(i['fields'])}) = {i['label']}"
                             for c, i in d.get("commands", {}).items())
        line = f"{d['name']} (комната: {d['room'] or 'не указана'}). Команды: {commands}"
        if states and d["id"] in states:
            attrs = states[d["id"]]["attributes"]
            extra = {k: attrs[k] for k in ("source_list", "sound_mode_list", "hvac_modes",
                                           "fan_modes", "effect_list") if attrs.get(k)}
            line += f". Состояние: {states[d['id']]['state']}. Варианты: {extra}"
        lines.append(line)
    return "\n".join(lines) or "Устройств пока нет."


def list_devices():
    """Устройства, их команды, состояние и допустимые значения."""
    return summary({s["entity_id"]: s for s in api("states")})


REMOTE_KEYS = {"up", "down", "left", "right", "select", "menu", "home", "play_pause"}


def device_command(name: str, command: str, params: str = "{}"):
    query = name.lower().strip()
    devices = data["devices"]
    found = ([d for d in devices if d["name"].lower() == query]
             or [d for d in devices if d["room"].lower() == query and query])
    if not found:
        found = [d for d in devices if query and query in d["name"].lower()]
        if len(found) > 1:
            return "Уточни устройство: " + ", ".join(d["name"] for d in found)
    if not found:
        return "Нет такого устройства.\n" + summary()
    try:
        values = json.loads(params or "{}")
    except ValueError:
        values = None
    if not isinstance(values, dict):
        return "params должен быть JSON-объектом."
    plan = []
    for device in found:                 # сначала проверяем всё, потом выполняем
        key = pick(device, command)
        if not key:
            return f"У «{device['name']}» нет такой команды. Ничего не выполнено."
        extra = set(values) - set(device["commands"][key]["fields"])
        if extra:
            return f"Недопустимые параметры: {', '.join(extra)}. Ничего не выполнено."
        if key == "remote.send_command" and str(values.get("command")) not in REMOTE_KEYS:
            return "Кнопка пульта должна быть одной из: " + ", ".join(sorted(REMOTE_KEYS))
        plan.append((device, key))
    for device, key in plan:
        run(device, key, values)
    return "Отправлено: " + ", ".join(d["name"] for d, _ in plan)


def install(jarvis, emit):
    def show_home():
        emit("home", None)
        return "Открыл устройства."

    jarvis.register(show_home, "Открывает вкладку устройств умного дома.")
    jarvis.register(list_devices, "Состояние устройств и значения: приложения, источники, режимы.")
    jarvis.register(device_command, "Выполняет команду устройства умного дома.",
                    {"name": (jarvis.STRING, "Название устройства или комнаты"),
                     "command": (jarvis.STRING, "Имя команды из списка, например turn_on"),
                     "params": (jarvis.STRING, "JSON с параметрами команды")},
                    optional=("params",))
    make_config = jarvis.make_live_config

    def config_with_home():          # Джарвис узнаёт команды перед каждым разговором
        config = make_config()
        config.system_instruction += (
            "\nУМНЫЙ ДОМ. Управляй через device_command. Перед выбором приложения или режима "
            "вызови list_devices. Кнопки пульта: command send_command, params "
            "{\"command\": \"up|down|left|right|select|menu|home\"}.\n" + summary())
        return config

    jarvis.make_live_config = config_with_home


def button(text, action, name="", picture=""):
    item = QPushButton()
    i18n.set_text(item, text)
    if picture:
        item.setIcon(icons.icon(picture, "#111111" if name == "main" else "#8a8d99"))
    item.setObjectName(name)
    item.setCursor(Qt.PointingHandCursor)
    item.clicked.connect(lambda _=False: action())
    return item


def text(value, name=""):
    item = QLabel()
    i18n.set_text(item, value)
    item.setObjectName(name)
    return item


class Dashboard(QStackedWidget):
    """Экраны: список, добавление, устройство, подключение."""
    loaded = Signal(object, str)
    changed = Signal()           # пора подогнать высоту панели

    def __init__(self):
        super().__init__()
        self.states, self.busy, self.device = {}, False, None

        home, box = self.page()
        top = QHBoxLayout()
        top.addWidget(button("Добавить", self.open_add, "main", "plus"), 1)
        top.addWidget(button("Подключение", lambda: self.setCurrentIndex(3)))
        box.addLayout(top)
        self.note = text("", "sub")
        self.note.setWordWrap(True)
        box.addWidget(self.note)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        self.cards = QVBoxLayout(content)
        self.cards.setContentsMargins(0, 0, 0, 0)
        self.cards.setAlignment(Qt.AlignTop)
        area.setWidget(content)
        box.addWidget(area)

        _, box = self.page("Новое устройство")
        self.search = QLineEdit(placeholderText="Поиск…")
        self.found = QListWidget()
        self.search.textChanged.connect(self.filter)
        self.found.itemClicked.connect(self.add)
        box.addWidget(self.search)
        box.addWidget(self.found)

        _, box = self.page("Настройка")
        self.name = QLineEdit(placeholderText="Как называть голосом")
        self.room = QLineEdit(placeholderText="Комната")
        fields = QHBoxLayout()
        fields.addWidget(self.name, 3)
        fields.addWidget(self.room, 2)
        box.addLayout(fields)
        box.addWidget(text("Что разрешено Джарвису (двойной клик проверяет команду)", "sub"))
        self.commands = QListWidget()
        self.commands.itemDoubleClicked.connect(self.test)
        box.addWidget(self.commands)
        self.result = text("", "sub")
        self.result.setWordWrap(True)
        box.addWidget(self.result)
        bottom = QHBoxLayout()
        bottom.addWidget(button("Удалить", self.remove))
        bottom.addWidget(button("Сохранить", self.apply_device, "main"), 1)
        box.addLayout(bottom)

        _, box = self.page("Home Assistant")
        self.url = QLineEdit(data["url"])
        self.token = QLineEdit(placeholderText="Долгосрочный токен")
        self.token.setEchoMode(QLineEdit.Password)
        for widget in (text("Адрес", "sub"), self.url, text("Токен", "sub"), self.token,
                       button("Вставить из буфера", lambda: self.token.setText(
                           QGuiApplication.clipboard().text().strip())),
                       button("Подключить", self.save_ha, "main")):
            box.addWidget(widget)
        self.status = text("", "sub")
        self.status.setWordWrap(True)
        box.addWidget(self.status)
        box.addStretch()

        self.loaded.connect(self.update_states)
        QTimer(self, timeout=self.refresh, interval=4000).start()
        self.currentChanged.connect(lambda _: self.changed.emit())
        self.draw()

    def wanted(self):
        """Высота под содержимое: список растёт вместе с числом устройств."""
        if self.currentIndex() == 0:
            note = 30 if self.note.text() else 0
            return min(460, 62 + note + max(1, len(data["devices"])) * 75)
        return 320 if self.currentIndex() == 3 else 420

    def page(self, title=""):
        widget = QWidget()
        box = QVBoxLayout(widget)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(8)
        if title:
            row = QHBoxLayout()
            row.addWidget(button("", lambda: self.setCurrentIndex(0), "icon", "back"))
            row.addWidget(text(title, "name"), 1)
            box.addLayout(row)
        self.addWidget(widget)
        return widget, box

    def showEvent(self, _):
        self.refresh()

    def refresh(self, force=False):
        if self.busy or not (force or self.isVisible()) or not data["devices"]:
            return
        self.busy = True

        def work():                  # сеть в отдельном потоке, чтобы окно не зависало
            try:
                self.loaded.emit({s["entity_id"]: s for s in api("states")}, "")
            except Exception as error:
                self.loaded.emit({}, f"Нет связи с Home Assistant: {error}")
        threading.Thread(target=work, daemon=True).start()

    def update_states(self, states, error):
        self.busy = False
        changed = {k: v["state"] for k, v in states.items()} != {
            k: v["state"] for k, v in self.states.items()}
        self.states = states
        if self.note.text() != error:
            i18n.set_text(self.note, error)
            changed = True
        if changed:
            self.draw()

    def draw(self):
        self.note.setVisible(bool(self.note.text()))
        QTimer.singleShot(0, self.changed.emit)
        while self.cards.count():
            old = self.cards.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        if not data["devices"]:
            self.cards.addWidget(text("Пока пусто. Нажмите «Добавить».", "sub"))
        for device in data["devices"]:
            state = self.states.get(device["id"], {}).get("state", "…")
            card = QFrame()
            card.setObjectName("card")
            card.setFixedHeight(68)
            row = QHBoxLayout(card)
            picture = QLabel()
            picture.setPixmap(icons.pixmap(device["id"].split(".")[0], theme.accent(), 24))
            row.addWidget(picture)
            names = QVBoxLayout()
            names.addWidget(text(device["name"], "name"))
            names.addWidget(text(" · ".join(filter(None, (device["room"], state))), "sub"))
            row.addLayout(names, 1)
            power = button("", lambda d=device: self.toggle(d), "icon", "power")
            power.setProperty("on", state not in ("off", "standby", "closed", "unavailable",
                                                  "…", "docked"))
            row.addWidget(power)
            row.addWidget(button("", lambda d=device: self.configure(d), "icon", "settings"))
            self.cards.addWidget(card)

    def toggle(self, device):
        command = pick(device, "toggle") or pick(device, "turn_on")
        if not command:
            self.configure(device)
            return

        def work():
            try:
                run(device, command)
            except Exception as error:
                self.loaded.emit(self.states, f"Не получилось: {error}")
        threading.Thread(target=work, daemon=True).start()
        QTimer.singleShot(900, self.refresh)

    def open_add(self):
        try:
            self.states = {s["entity_id"]: s for s in api("states")}
        except Exception as error:
            i18n.set_text(self.note, f"Сначала настройте подключение: {error}")
            self.draw()
            return
        used = {d["id"] for d in data["devices"]}
        self.found.clear()
        self.search.clear()
        for entity, state in sorted(self.states.items()):
            domain = entity.split(".")[0]
            if domain in ICONS and entity not in used:
                title = state["attributes"].get("friendly_name", entity)
                item = QListWidgetItem(icons.icon(domain), title)
                item.setData(Qt.UserRole, (entity, title))
                item.setToolTip(entity)
                self.found.addItem(item)
        self.setCurrentIndex(1)

    def filter(self, query):
        for i in range(self.found.count()):
            item = self.found.item(i)
            haystack = item.text() + " " + item.data(Qt.UserRole)[0]
            item.setHidden(query.lower() not in haystack.lower())

    def add(self, item):
        entity, title = item.data(Qt.UserRole)
        self.configure({"id": entity, "name": title, "room": "",
                        "icon": ICONS[entity.split(".")[0]]})

    def configure(self, device):
        try:
            self.states = {s["entity_id"]: s for s in api("states")}
            self.available = catalog(device["id"], self.states)
        except Exception as error:
            print(f"[HA] {type(error).__name__}: {error}")
            i18n.set_text(self.note, f"Не получил команды устройства: {error}")
            self.draw()
            self.setCurrentIndex(0)
            return
        self.device = device
        self.name.setText(device["name"])
        self.room.setText(device["room"])
        i18n.set_text(self.result, "")
        self.commands.clear()
        chosen = device.get("commands")
        for command, info in self.available.items():
            item = QListWidgetItem(info["label"])
            item.setData(Qt.UserRole, command)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if chosen is None or command in chosen
                               else Qt.Unchecked)
            self.commands.addItem(item)
        self.setCurrentIndex(2)

    def test(self, item):
        command = item.data(Qt.UserRole)
        if self.available[command]["fields"] and not command.endswith(("turn_on", "turn_off")):
            i18n.set_text(self.result, "Этой команде нужно значение, проверьте её голосом.")
            return
        try:
            run(self.device, command)
            i18n.set_text(self.result, "✔ Команда отправлена")
        except Exception as error:
            i18n.set_text(self.result, f"✖ {error}")

    def apply_device(self):
        items = [self.commands.item(i) for i in range(self.commands.count())]
        self.device.update(
            name=self.name.text().strip() or self.device["id"], room=self.room.text().strip(),
            commands={i.data(Qt.UserRole): self.available[i.data(Qt.UserRole)]
                      for i in items if i.checkState() == Qt.Checked})
        if self.device not in data["devices"]:
            data["devices"].append(self.device)
        save()
        i18n.set_text(self.note, "")
        self.draw()
        self.setCurrentIndex(0)

    def remove(self):
        if self.device in data["devices"]:
            data["devices"].remove(self.device)
            save()
            self.draw()
        self.setCurrentIndex(0)

    def save_ha(self):
        url = self.url.text().strip().rstrip("/")
        if url and "://" not in url:
            url = "http://" + url
        data["url"] = url
        self.url.setText(url)
        token = "".join(self.token.text().split())     # убираем случайные переносы и пробелы
        try:
            if token:
                keys.put("ha", token)
            save()
            if not keys.get("ha"):
                raise RuntimeError("токен не сохранился")
            api("")                                    # проверочный запрос
        except Exception as error:
            print(f"[HA] {type(error).__name__}: {error}")
            hint = ("токен не принят, создайте новый" if "401" in str(error)
                    else f"{type(error).__name__}: {error}")
            i18n.set_text(self.status, f"✖ {hint}")
            return
        self.token.clear()
        i18n.set_text(self.status, "")
        self.setCurrentIndex(0)
        i18n.set_text(self.note, "✔ Подключено")
        self.draw()
        self.refresh(True)
