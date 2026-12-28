"""Конструктор виджетов: Джарвис описывает блоки, мы их рисуем."""
import json, urllib.request

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QCheckBox, QGridLayout, QLabel, QProgressBar, QPushButton,
                               QSizePolicy, QWidget)
import theme
import i18n


class Chart(QWidget):
    def __init__(self, labels, values, line):
        super().__init__()
        self.labels, self.values, self.line = labels, values, line
        self.setFixedHeight(130)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        low, high = min(0, *self.values), max(0, *self.values)
        span = (high - low) or 1
        step = self.width() / len(self.values)
        y = lambda v: 18 + (high - v) / span * (self.height() - 40)
        accent = QColor(theme.accent())
        previous = None
        for i, value in enumerate(self.values):
            x = step * i + step / 2
            if self.line:
                point = QPointF(x, y(value))
                p.setPen(QPen(accent, 2.5))
                if previous:
                    p.drawLine(previous, point)
                p.setBrush(accent)
                p.drawEllipse(point, 3, 3)
                previous = point
            else:
                p.setPen(Qt.NoPen)
                p.setBrush(accent)
                top, bottom = sorted((y(value), y(0)))
                p.drawRoundedRect(QRectF(x - step * .3, top, step * .6, max(2, bottom - top)), 5, 5)
            p.setPen(QColor(theme.t()["text"]))
            p.drawText(QRectF(x - step / 2, y(value) - 18, step, 14), Qt.AlignCenter, f"{value:g}")
            p.setPen(QColor(theme.t()["dim"]))
            p.drawText(QRectF(x - step / 2, self.height() - 16, step, 14), Qt.AlignCenter,
                       str(self.labels[i])[:8] if i < len(self.labels) else "")


def label(value, name=""):
    item = QLabel()
    i18n.set_text(item, str(value)[:600])
    item.setTextFormat(Qt.PlainText)
    item.setWordWrap(True)
    item.setObjectName(name)
    return item


def make(block, send):
    kind = block["type"]
    if kind == "big":
        return label(block["text"], "big")
    if kind in ("text", "caption"):
        return label(block["text"], "sub" if kind == "caption" else "")
    if kind == "progress":
        bar = QProgressBar()
        bar.setValue(max(0, min(100, int(block["value"]))))
        bar.setFormat(f"{str(block.get('label', ''))[:40]}  %p%")
        return bar
    if kind == "chart":
        values = [float(v) for v in block["values"][:12]]
        return Chart(block.get("labels", []), values, block.get("style") == "line")
    if kind == "button":
        item = QPushButton()
        i18n.set_text(item, str(block["label"])[:40])
        item.setObjectName("chip")
        item.setToolTip(str(block["command"]))       # видно, что именно будет отправлено
        item.clicked.connect(lambda _=False: send(str(block["command"])[:200]))
        return item
    if kind == "image":
        picture = QPixmap()
        picture.loadFromData(block["data"])
        item = QLabel()
        item.setPixmap(picture.scaled(460, 240, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        return item
    box = QWidget()
    grid = QGridLayout(box)
    grid.setContentsMargins(0, 0, 0, 0)
    if kind == "list":
        for row, text in enumerate(block["items"][:10]):
            grid.addWidget(QCheckBox(str(text)[:55]), row, 0)
    elif kind == "table":
        for row, cells in enumerate(block["rows"][:10]):
            for column, cell in enumerate(cells[:4]):
                grid.addWidget(label(cell, "sub" if row == 0 else ""), row, column)
    else:
        raise ValueError(f"неизвестный блок {kind}")
    return box


def build(panel, blocks, send):
    panel.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
    for block in blocks:
        try:
            panel.box.addWidget(make(block, send))
        except Exception as error:              # один плохой блок не ломает весь виджет
            panel.box.addWidget(label(f"Блок не отрисован: {error}", "sub"))


def install(jarvis, emit):
    def show_widget(title: str, blocks: str):
        try:
            items = json.loads(blocks)
            if not isinstance(items, list) or not items:
                raise ValueError("нужен непустой массив")
            items = items[:8]
            for block in items:
                if block.get("type") == "image":
                    url = str(block["url"])
                    if not url.startswith("https://"):
                        raise ValueError("картинки только по https")
                    with urllib.request.urlopen(url, timeout=8) as response:
                        block["data"] = response.read(4_000_000)
        except Exception as error:
            return f"Виджет не создан: {error}"
        emit("widget", (str(title)[:40], items))
        return "Виджет на экране."

    jarvis.register(show_widget, "Рисует на экране виджет из блоков. Тот же title заменяет виджет.",
                    {"title": (jarvis.STRING, "Заголовок"),
                     "blocks": (jarvis.STRING, "JSON-массив блоков")})
    jarvis.SYSTEM_PROMPT += """
ВИДЖЕТЫ: всё, что удобнее увидеть, выводи через show_widget. Блоки:
{"type":"big","text"}, {"type":"text","text"}, {"type":"caption","text"},
{"type":"list","items":[...]}, {"type":"table","rows":[[заголовки],[...]]},
{"type":"progress","value":0..100,"label"}, {"type":"chart","style":"bar|line","labels":[],"values":[]},
{"type":"image","url":"https://..."}, {"type":"button","label","command":"фраза, которую отправить"}.
Комбинируй блоки. Цифры и факты бери из инструментов, не выдумывай.
Для одного пользовательского запроса вызывай show_widget не более одного раза. Если нужно показать несколько частей ответа, объедини их в один виджет.
"""
