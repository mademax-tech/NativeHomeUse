"""Перевод интерфейса на лету и защита настроек от прокрутки колесом."""
import re

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import (QAbstractSpinBox, QApplication, QCheckBox, QComboBox, QLabel,
                               QLineEdit, QListWidget, QPlainTextEdit, QPushButton, QScrollArea,
                               QSlider)
import bubbles
import settings

ORIG = Qt.UserRole + 1
TABLE = """
Чат|Чат|Chat
ОБНОВЛЕНИЯ|ОНОВЛЕННЯ|UPDATES
Проверить обновления|Перевірити оновлення|Check for updates
Проверяю обновления…|Перевіряю оновлення…|Checking for updates…
У вас актуальная версия|У вас актуальна версія|You're up to date
Не удалось проверить обновления. Попробуйте позже.|Не вдалося перевірити оновлення. Спробуйте пізніше.|Could not check for updates. Try again later.
Проверка доступна в установленной версии.|Перевірка доступна в установленій версії.|Update checks are available in the installed app.
МОДЕЛЬ|МОДЕЛЬ|MODEL
Режим|Режим|Mode
Gemini Live (голос в голос)|Gemini Live (голос у голос)|Gemini Live (speech to speech)
Текстовая модель|Текстова модель|Text model
Провайдер|Провайдер|Provider
Адрес API|Адреса API|API address
Ключ API|Ключ API|API key
Модель текста|Модель тексту|Text model name
Обновить список моделей|Оновити список моделей|Refresh model list
Язык распознавания|Мова розпізнавання|Recognition language
Как язык интерфейса|Як мова інтерфейсу|Same as interface
Озвучка|Озвучення|Voice output
Голос Windows|Голос Windows|Windows voice
Без озвучки|Без озвучення|No voice
Ключ Fish Audio|Ключ Fish Audio|Fish Audio key
Голос Fish Audio|Голос Fish Audio|Fish Audio voice
Модель Fish Audio|Модель Fish Audio|Fish Audio model
ID голоса с fish.audio|ID голосу з fish.audio|Voice ID from fish.audio
ОЗВУЧКА|ОЗВУЧЕННЯ|VOICE OUTPUT
Загружаю список моделей…|Завантажую список моделей…|Loading model list…
Скачиваю модель распознавания…|Завантажую модель розпізнавання…|Downloading speech model…
НАСТРОЙКА|НАЛАШТУВАННЯ|SETUP
РАСПОЗНАВАНИЕ|РОЗПІЗНАВАННЯ|SPEECH RECOGNITION
Дом|Дім|Home
Устройства|Пристрої|Devices
Сценарии|Сценарії|Scenes
Расписание|Розклад|Schedule
Добавить|Додати|Add
Подключение|Підключення|Connection
Подключить|Підключити|Connect
Сохранить|Зберегти|Save
Удалить|Видалити|Delete
Запланировать|Запланувати|Schedule it
Каждый день|Щодня|Every day
Один раз|Один раз|Once
Новый сценарий|Новий сценарій|New scene
Новое напоминание|Нове нагадування|New reminder
Сохранить сценарий|Зберегти сценарій|Save scene
Сценарий|Сценарій|Scene
Напоминание|Нагадування|Reminder
КОГДА|КОЛИ|WHEN
ЧТО|ЩО|WHAT
ЧТО СДЕЛАТЬ|ЩО ЗРОБИТИ|WHAT TO DO
Только напомнить|Лише нагадати|Just remind
Запустить|Запустити|Run
Изменить|Змінити|Edit
Убрать шаг|Прибрати крок|Remove step
Добавить шаг|Додати крок|Add step
Назад|Назад|Back
Новое устройство|Новий пристрій|New device
Настройка|Налаштування|Setup
Поиск…|Пошук…|Search…
Название, например «Кино»|Назва, наприклад «Кіно»|Name, e.g. “Movie”
О чём напомнить|Про що нагадати|Reminder text
Как называть голосом|Як називати голосом|Spoken name
Комната|Кімната|Room
Адрес|Адреса|Address
Токен|Токен|Token
Долгосрочный токен|Довгостроковий токен|Long-lived token
Вставить из буфера|Вставити з буфера|Paste
Что разрешено Native Home Use (двойной клик проверяет команду)|Що дозволено Native Home Use (подвійний клік перевіряє)|Allowed commands (double-click to test)
Пока пусто. Нажмите «Добавить».|Поки порожньо. Натисніть «Додати».|Nothing yet. Press “Add”.
Спросите что-нибудь…|Запитайте щось…|Ask anything…
Что умеешь?|Що вмієш?|What can you do?
Погода|Погода|Weather
Таймер 5 мин|Таймер 5 хв|5 min timer
Система|Система|System
СИСТЕМА|СИСТЕМА|SYSTEM
Загружаюсь…|Завантажуюсь…|Loading…
Слушаю…|Слухаю…|Listening…
Думаю…|Думаю…|Thinking…
Отвечаю|Відповідаю|Speaking
Микрофон выключен|Мікрофон вимкнено|Microphone off
Микрофон включён|Мікрофон увімкнено|Microphone on
ОФОРМЛЕНИЕ|ВИГЛЯД|APPEARANCE
АССИСТЕНТ|АСИСТЕНТ|ASSISTANT
Тема|Тема|Theme
Тёмная|Темна|Dark
Полночь|Північ|Midnight
Светлая|Світла|Light
Стекло|Скло|Glass
Акцент|Акцент|Accent
Анимации (после перезапуска)|Анімації (після перезапуску)|Animations (after restart)
Показывать HUD на скриншотах|Показувати HUD на знімках екрана|Show HUD in screenshots
Запускать вместе с Windows|Запускати разом із Windows|Launch with Windows
Экспериментальная функция|Експериментальна функція|Experimental feature
Ключ Gemini|Ключ Gemini|Gemini key
оставьте пустым, чтобы не менять|залиште порожнім, щоб не змінювати|leave empty to keep
Ваше имя|Ваше ім'я|Your name
Город|Місто|City
Голос|Голос|Voice
Модель|Модель|Model
Фраза (после перезапуска)|Фраза (після перезапуску)|Wake word (after restart)
Где панель|Де панель|Panel position
по центру|по центру|center
слева|зліва|left
справа|справа|right
Микрофон|Мікрофон|Microphone
Вывод звука|Вивід звуку|Speakers
По умолчанию|За замовчуванням|Default
Язык|Мова|Language
Показывать сообщения об ошибках|Показувати повідомлення про помилки|Show error messages
Поиск Google (тратит квоту)|Пошук Google (витрачає квоту)|Google search (uses quota)
Перебивать голосом (нужны наушники)|Перебивати голосом (потрібні навушники)|Voice interrupt (needs headphones)
Характер и правила: «отвечай с юмором»…|Характер і правила: «відповідай з гумором»…|Personality and rules…
Сохранено и останется после перезапуска.|Збережено назавжди.|Saved.
Настройки (Esc закрывает)|Налаштування (Esc закриває)|Settings (Esc closes)
Свернуть в кружок|Згорнути в кружок|Minimize to circle
Выключить Native Home Use|Вимкнути Native Home Use|Quit Native Home Use
Раскрыть|Розгорнути|Expand
Клик: говорить или остановить. Правый клик: микрофон|Клік: говорити чи зупинити. Правий клік: мікрофон|Click: talk or stop. Right click: mic
Включить|Увімкнути|Turn on
Выключить|Вимкнути|Turn off
Переключить|Перемкнути|Toggle
Воспроизвести|Відтворити|Play
Пауза|Пауза|Pause
Стоп|Стоп|Stop
Следующее|Наступне|Next
Предыдущее|Попереднє|Previous
Громче|Гучніше|Volume up
Тише|Тихіше|Volume down
Задать громкость|Задати гучність|Set volume
Без звука|Без звуку|Mute
Кнопки пульта|Кнопки пульта|Remote buttons
ТАЙМЕР ЗАВЕРШЁН|ТАЙМЕР ЗАВЕРШЕНО|TIMER DONE
СБОЙ СВЯЗИ|ЗБІЙ ЗВ'ЯЗКУ|CONNECTION ERROR
"""
WORDS = {line.split("|")[0]: line.split("|")[1:] for line in TABLE.strip().splitlines()}
# сообщения: русский|украинский|английский
for row in """Проверяю…|Перевіряю…|Checking…
Говорите…|Говоріть…|Speak now…
Воспроизвожу запись…|Відтворюю запис…|Playing it back…
✕ Микрофон молчит. Выберите другой или проверьте доступ в параметрах Windows.|✕ Мікрофон мовчить. Виберіть інший або перевірте доступ у Windows.|✕ The microphone is silent. Pick another or check access in Windows settings.
✓ Микрофон работает.|✓ Мікрофон працює.|✓ Microphone works.
Слышно тихо: увеличьте уровень микрофона.|Чути тихо: збільште рівень мікрофона.|Too quiet: raise the microphone level.
Должны были прозвучать три ноты. Если тихо, выберите другое устройство.|Мали прозвучати три ноти. Якщо тихо, виберіть інший пристрій.|You should have heard three notes. If not, pick another device.
Укажите адрес API.|Вкажіть адресу API.|Enter the API address.
Введите ключ API.|Введіть ключ API.|Enter the API key.
✓ Подключено за {ms} мс, моделей: {n}.|✓ Підключено за {ms} мс, моделей: {n}.|✓ Connected in {ms} ms, models: {n}.
не настроен|не налаштовано|not set up
Выберите голос в списке.|Виберіть голос у списку.|Select a voice in the list.
Для прослушивания голосов Gemini нужен ключ Gemini.|Для прослуховування потрібен ключ Gemini.|A Gemini key is needed to preview voices.
Для прослушивания нужен ключ Fish Audio.|Для прослуховування потрібен ключ Fish Audio.|A Fish Audio key is needed to preview.
Загружаю каталог…|Завантажую каталог…|Loading catalog…
Готовлю образец…|Готую зразок…|Preparing a sample…
Голосов: {n}|Голосів: {n}|Voices: {n}
✓ Выбран голос: {name}|✓ Вибрано голос: {name}|✓ Voice selected: {name}
Кончилась квота Gemini. Подождите или проверьте лимиты на ai.dev/rate-limit.|Квота Gemini скінчилась. Зачекайте або перевірте ai.dev/rate-limit.|Gemini quota is used up. Wait or check ai.dev/rate-limit.
Ключ Gemini не принят. Вставьте новый в настройках.|Ключ Gemini не прийнято. Вставте новий.|Gemini key rejected. Paste a new one.
Нет интернета. Проверьте подключение.|Немає інтернету.|No internet connection.
Сервер не отвечает. Попробуйте ещё раз.|Сервер не відповідає.|The server is not responding. Try again.
Превышен лимит запросов. Подождите минуту и повторите.|Перевищено ліміт запитів.|Rate limit reached. Wait a minute.
У ключа нет доступа. Проверьте права или создайте новый ключ.|Ключ не має доступу.|This key has no access. Create a new one.
Микрофон не найден. Выберите другой в настройках.|Мікрофон не знайдено.|Microphone not found. Pick another.
Что-то пошло не так|Щось пішло не так|Something went wrong
Ключ не принят.|Ключ не прийнято.|Key rejected.
Нет доступа с этим ключом.|Немає доступу з цим ключем.|No access with this key.
Не найдена модель или адрес API.|Не знайдено модель або адресу API.|Model or API address not found.
Кончилась квота или слишком частые запросы.|Квота скінчилась або забагато запитів.|Quota used up or too many requests.
Провайдер вернул ошибку.|Провайдер повернув помилку.|The provider returned an error.
Добавьте ключ Gemini в настройках или выберите текстовую модель.|Додайте ключ Gemini або виберіть текстову модель.|Add a Gemini key or choose a text model.
Укажите адрес API в настройках.|Вкажіть адресу API.|Set the API address in settings.
Выберите модель в настройках.|Виберіть модель.|Choose a model in settings.
Ключ Gemini|Ключ Gemini|Gemini key""".splitlines():
    ru, uk, en = row.split("|")
    WORDS[ru] = [uk, en]
# надписи с изменяющейся частью переводим по началу
PARTS = """Моделей: |Моделей: |Models: 
Шагов: |Кроків: |Steps: 
Непрозрачность: |Непрозорість: |Opacity: 
Высота чата: до |Висота чату: до |Chat height: up to 
Строгость фразы: |Суворість фрази: |Wake strictness: 
Пауза: |Пауза: |Silence: 
Доступно обновление:|Доступне оновлення:|Update available:
ПОГОДА · |ПОГОДА · |WEATHER · 
ТАЙМЕР · |ТАЙМЕР · |TIMER · 
Скажите «|Скажіть «|Say “"""
PARTS = [line.split("|") for line in PARTS.splitlines()]


def tr(text):
    column = {"Українська": 0, "English": 1}.get(settings.values.get("lang"))
    if column is None:
        return text
    if text in WORDS:
        return WORDS[text][column]
    for start, *variants in PARTS:
        if text.startswith(start):
            return variants[column] + text[len(start):]
    return text


def set_text(widget, text):
    """Translate changing UI text before Qt paints it, avoiding language flashes."""
    original = str(text)
    translated_text = tr(original)
    widget.setProperty("ru_text", original)
    widget.setProperty("shown_text", translated_text)
    widget.setText(translated_text)


def set_hint(widget, text):
    original = str(text)
    translated_text = tr(original)
    widget.setProperty("ru_hint", original)
    widget.setProperty("shown_hint", translated_text)
    widget.setPlaceholderText(translated_text)


def swap(widget, key, current, apply):
    """Помнит русский оригинал, чтобы язык переключался в обе стороны."""
    original, shown = widget.property("ru_" + key), widget.property("shown_" + key)
    if original is None or current != shown:          # текст задала программа
        original = current
        widget.setProperty("ru_" + key, original)
    new = tr(original)
    widget.setProperty("shown_" + key, new)
    if new != current:
        apply(new)


def items(owner, count, text, data, set_data, set_text):
    for i in range(count):
        if data(i) is None:
            set_data(i, text(i))
        new = tr(data(i))
        if new != text(i):
            set_text(i, new)


def original(box):
    """Значение списка на русском, независимо от языка интерфейса."""
    return box.itemData(box.currentIndex(), ORIG) or box.currentText()


translated = False


def translate():
    global translated
    foreign = settings.values.get("lang", "Русский") != "Русский"
    if not foreign and not translated:          # на русском обходить виджеты незачем
        return
    translated = foreign
    for widget in QApplication.allWidgets():
        parent = widget.parentWidget()
        while parent and not isinstance(parent, bubbles.Chat):
            parent = parent.parentWidget()
        if parent:                                    # сообщения чата не переводим
            continue
        if widget.toolTip():
            swap(widget, "tip", widget.toolTip(), widget.setToolTip)
        if isinstance(widget, (QLabel, QPushButton, QCheckBox)) and widget.text():
            swap(widget, "text", widget.text(), widget.setText)
        elif isinstance(widget, (QLineEdit, QPlainTextEdit)) and widget.placeholderText():
            swap(widget, "hint", widget.placeholderText(), widget.setPlaceholderText)
        elif isinstance(widget, QComboBox) and not widget.isEditable():
            items(widget, widget.count(), widget.itemText,
                  lambda i, w=widget: w.itemData(i, ORIG),
                  lambda i, v, w=widget: w.setItemData(i, v, ORIG), widget.setItemText)
        elif isinstance(widget, QListWidget):
            items(widget, widget.count(), lambda i, w=widget: w.item(i).text(),
                  lambda i, w=widget: w.item(i).data(ORIG),
                  lambda i, v, w=widget: w.item(i).setData(ORIG, v),
                  lambda i, v, w=widget: w.item(i).setText(v))


class NoWheel(QObject):
    """Колесо над ползунком или списком прокручивает страницу, а не меняет значение."""
    def eventFilter(self, widget, event):
        if event.type() == QEvent.Wheel and isinstance(widget, (QSlider, QComboBox, QAbstractSpinBox)):
            area = widget.parentWidget()          # отдаём прокрутку странице
            while area and not isinstance(area, QScrollArea):
                area = area.parentWidget()
            if area:
                QApplication.sendEvent(area.viewport(), QWheelEvent(
                    event.position(), event.globalPosition(), event.pixelDelta(),
                    event.angleDelta(), event.buttons(), event.modifiers(), event.phase(),
                    event.inverted()))
            event.accept()
            return True
        return False
