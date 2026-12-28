"""«Жидкое стекло»: размытый фон за окном и блики.

Окна Джарвиса исключены из захвата экрана, поэтому снимок области под окном
показывает именно то, что лежит позади него."""
import ctypes, threading, time
from ctypes import wintypes

import mss
import mss.windows
from PIL import Image, ImageEnhance, ImageFilter, ImageStat
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication
import settings

mss.windows.CAPTUREBLT = 0          # без этого мигает курсор мыши
FPS = 30
SCALE = 6                           # размываем уменьшенную копию: быстро и мягко
frame = None                        # (номер, сильное размытие, слабое, яркость, ширина, высота)
clean_small = None                  # последний кадр без окон приложения
used = 0.0
worker = None
overlay_handles = ()
handles_lock = threading.Lock()
last_overlay_rects = {}
retired_overlay_rects = []


def set_overlay_handles(handles):
    global overlay_handles
    with handles_lock:
        overlay_handles = tuple(handles)


def to_qt(image):
    data = image.convert("RGBA").tobytes()                # альфа 255: слой точно непрозрачен
    return QImage(data, image.width, image.height, QImage.Format_RGBA8888).copy()


def make_frame(screen, number):
    global clean_small, last_overlay_rects, retired_overlay_rects
    raw = screen.grab(screen.monitors[1])
    image = Image.frombuffer("RGB", raw.size, raw.bgra, "raw", "BGRX", 0, 1)
    small = ImageEnhance.Color(image.reduce(SCALE)).enhance(1.6)
    if settings.values.get("capture_allowed", False) and clean_small is not None:
        monitor = screen.monitors[1]
        patched = small.copy()
        user32 = ctypes.windll.user32
        with handles_lock:
            handles = overlay_handles
        current_rects = {}
        for handle in handles:
            rect = wintypes.RECT()
            if not user32.IsWindowVisible(handle) or not user32.GetWindowRect(handle, ctypes.byref(rect)):
                continue
            current_rects[handle] = (rect.left, rect.top, rect.right, rect.bottom)
        now = time.monotonic()
        for handle, old_rect in last_overlay_rects.items():
            if current_rects.get(handle) != old_rect:
                retired_overlay_rects.append((old_rect, now + 0.2))
        last_overlay_rects = current_rects
        retired_overlay_rects = [(rect, until) for rect, until in retired_overlay_rects if until > now]
        rects = list(current_rects.values()) + [rect for rect, _ in retired_overlay_rects]
        for left_px, top_px, right_px, bottom_px in rects:
            left = max(0, int((left_px - monitor["left"] - 12) / SCALE))
            top = max(0, int((top_px - monitor["top"] - 12) / SCALE))
            right = min(patched.width, int((right_px - monitor["left"] + 12) / SCALE))
            bottom = min(patched.height, int((bottom_px - monitor["top"] + 12) / SCALE))
            if right > left and bottom > top:
                patched.paste(clean_small.crop((left, top, right, bottom)), (left, top))
        small = patched
    clean_small = small.copy()
    return (number, to_qt(small.filter(ImageFilter.GaussianBlur(3))),
            to_qt(small.filter(ImageFilter.GaussianBlur(1))),
            ImageStat.Stat(small.convert("L")).mean[0] / 255, raw.width, raw.height)


def prime():
    """Capture one clean background before the HUD becomes visible."""
    global frame
    with mss.mss() as screen:
        frame = make_frame(screen, 1)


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
                number += 1
                frame = make_frame(screen, number)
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
