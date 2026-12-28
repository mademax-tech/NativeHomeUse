"""Линейные SVG-иконки в одном стиле."""
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QIconEngine, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
import theme

P = {
    "stop": '<rect x="7" y="7" width="10" height="10" rx="2"/>',
    "settings": '<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>',
    "mini": '<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2"/>',
    "minus": '<path d="M6 12h12"/>', "close": '<path d="M7 7l10 10M17 7L7 17"/>',
    "monitor": '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M9 21h6M12 17v4"/>',
    "capture": '<rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="12" cy="12" r="4"/><path d="M8 4l1-2h6l1 2"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>', "back": '<path d="M15 5l-7 7 7 7"/>',
    "down": '<path d="M6 9l6 6 6-6"/>', "power": '<path d="M12 3v9M7 6a8 8 0 1 0 10 0"/>',
    "light": '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3 11v1h6v-1a6 6 0 0 0-3-11z"/>',
    "switch": '<path d="M9 3v5M15 3v5M7 8h10v3a5 5 0 0 1-10 0zM12 16v5"/>',
    "fan": '<circle cx="12" cy="12" r="2"/><path d="M12 10c-1-8 8-6 2-1M14 13c7 3 0 9-2 1M10 13c-6 5-9-4 0-2"/>',
    "cover": '<path d="M4 4h16M6 4v16h12V4M6 9h12M6 14h12"/>',
    "climate": '<path d="M10 14V5a2 2 0 0 1 4 0v9a4 4 0 1 1-4 0z"/>',
    "media_player": '<rect x="3" y="5" width="18" height="12" rx="2"/><path d="M8 21h8"/>',
    "scene": '<path d="M12 3l2.5 6L21 12l-6.500 3L12 21l-2.500-6L3 12l6.500-3z"/>',
    "vacuum": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="9" r="2"/>',
}
P.update(film='<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M8 4v16M16 4v16M3 12h18"/>',
         moon='<path d="M20 14A8 8 0 1 1 10 4a7 7 0 0 0 10 10z"/>',
         sun='<circle cx="12" cy="12" r="4"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2"/>',
         home='<path d="M4 11l8-7 8 7M6 10v10h12V10"/>',
         music='<circle cx="7" cy="18" r="3"/><circle cx="18" cy="16" r="3"/><path d="M10 18V5l11-2v13"/>',
         game='<rect x="2" y="7" width="20" height="11" rx="5"/><path d="M7 10v5M4.5 12.5h5M16 11h.1M18 14h.1"/>',
         coffee='<path d="M4 9h13v5a6 6 0 0 1-12 0zM17 10h2a2 2 0 0 1 0 5h-2M8 3v3M12 3v3"/>',
         clock='<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
         play='<path d="M8 5l11 7-11 7z"/>', edit='<path d="M4 20h4L19 9l-4-4L4 16zM13 7l4 4"/>',
         trash='<path d="M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13"/>')
P.update(script=P["scene"], input_boolean=P["switch"])


def pixmap(name, color="#8a8d99", size=18):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
           f'stroke="{color}" stroke-width="1.8" stroke-linecap="round" '
           f'stroke-linejoin="round">{P.get(name, P["switch"])}</svg>')
    image = QPixmap(size * 2, size * 2)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    QSvgRenderer(QByteArray(svg.encode())).render(painter)
    painter.end()
    image.setDevicePixelRatio(2)
    return image


class Engine(QIconEngine):
    """Цвет выбирается в момент отрисовки, поэтому значки следуют за темой."""
    def __init__(self, name, color):
        super().__init__()
        self.name, self.color = name, color

    def pixmap(self, size, mode, state):
        color = self.color
        if color == "#8a8d99" and theme.is_glass():
            color = "#eef0f7"
        return pixmap(self.name, color, max(1, size.width()))

    def paint(self, painter, rect, mode, state):
        painter.drawPixmap(rect, self.pixmap(rect.size(), mode, state))

    def clone(self):
        return Engine(self.name, self.color)


def icon(name, color="#8a8d99"):
    return QIcon(Engine(name, color))
