"""«Жидкое стекло»: размытый фон за окном и блики.

Окна Джарвиса исключены из захвата экрана, поэтому снимок области под окном
показывает именно то, что лежит позади него."""
import threading, time

import mss
import mss.windows
from PIL import Image, ImageEnhance, ImageFilter, ImageStat
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication

mss.windows.CAPTUREBLT = 0          # без этого мигает курсор мыши
FPS = 30
SCALE = 6                           # размываем уменьшенную копию: быстро и мягко
frame = None                        # (номер, сильное размытие, слабое, яркость, ширина, высота)
used = 0.0
worker = None


def to_qt(image):
    data = image.convert("RGBA").tobytes()                # альфа 255: слой точно непрозрачен
    return QImage(data, image.width, image.height, QImage.Format_RGBA8888).copy()


def capture():
    """Фоновый поток: интерфейс никогда не ждёт захват экрана."""
    global frame
    number = 0
    with mss.mss() as screen:
        monitor = screen.monitors[1]
        while True:
            started = time.monotonic()
            if started - used > 1:          # стекло не видно: не тратим процессор
                time.sleep(0.1)
                continue
            try:
                raw = screen.grab(monitor)
                image = Image.frombuffer("RGB", raw.size, raw.bgra, "raw", "BGRX", 0, 1)
                small = image.reduce(SCALE)
                small = ImageEnhance.Color(small).enhance(1.6)
                number += 1
                frame = (number, to_qt(small.filter(ImageFilter.GaussianBlur(3))),
                         to_qt(small.filter(ImageFilter.GaussianBlur(1))),
                         ImageStat.Stat(small.convert("L")).mean[0] / 255, raw.width, raw.height)
            except Exception as error:      # например, заблокированный экран
                print(f"[СТЕКЛО] {error}")
                time.sleep(2)
            time.sleep(max(0.005, 1 / FPS - (time.monotonic() - started)))


def backdrop(widget, rect):
    global used, worker
    used = time.monotonic()
    if worker is None:
        worker = threading.Thread(target=capture, daemon=True)
        worker.start()
    if frame is None:
        return None
    _, soft, sharp, brightness, width, height = frame
    origin = widget.mapToGlobal(rect.topLeft().toPoint())
    screen = QApplication.primaryScreen().geometry()
    kx, ky = soft.width() / screen.width(), soft.height() / screen.height()
    source = QRectF((origin.x() - screen.x()) * kx, (origin.y() - screen.y()) * ky,
                    rect.width() * kx, rect.height() * ky)
    spots = [soft.pixelColor(min(soft.width() - 1, max(0, int(source.x() + source.width() * i / 6))),
                             min(soft.height() - 1, max(0, int(source.y() + source.height() * j / 6))))
             for i in range(1, 6) for j in range(1, 6)]
    brightness = max(c.lightnessF() for c in spots)       # равняемся на самое светлое место
    return soft, sharp, brightness, source


def paint(widget, p, rect, radius):
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    images = backdrop(widget, rect)
    p.save()
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.setClipPath(path)
    brightness = .2
    if images:
        soft, sharp, brightness, source = images
        p.drawImage(rect, soft, source)
    # чем светлее фон, тем плотнее затемнение, чтобы белый текст читался
    p.fillPath(path, QColor(14, 16, 24, int(85 + 145 * brightness)))
    sheen = QLinearGradient(rect.topLeft(), rect.bottomRight())
    for stop, alpha in ((0, 34), (.22, 8), (.6, 0), (1, 16)):
        sheen.setColorAt(stop, QColor(255, 255, 255, alpha))
    p.fillPath(path, sheen)
    p.setClipping(False)
    rim = QLinearGradient(rect.topLeft(), rect.bottomRight())
    for stop, alpha in ((0, 190), (.35, 45), (.65, 35), (1, 140)):
        rim.setColorAt(stop, QColor(255, 255, 255, alpha))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(rim, 1.3))
    p.drawPath(path)
    p.setPen(QPen(QColor(0, 0, 0, int(110 * brightness)), 1))    # контур, заметный на белом
    p.drawRoundedRect(rect.adjusted(-1, -1, 1, 1), radius + 1, radius + 1)
    p.restore()
    if not getattr(widget, "_glass_timer", None):          # перерисовка только при новом кадре
        widget._glass_timer = QTimer(widget, interval=int(1000 / FPS))
        widget._glass_timer.timeout.connect(lambda: refresh(widget))
        widget._glass_timer.start()


def refresh(widget):
    if widget.isVisible() and frame and frame[0] != getattr(widget, "_seen", 0):
        widget._seen = frame[0]
        widget.update()