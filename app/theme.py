"""Темы и акцент: один источник всех цветов."""
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication
import settings

ACCENTS = {"Небо": "#8ab4ff", "Лаванда": "#b79cff", "Мята": "#6fdcab",
           "Закат": "#ffab6b", "Роза": "#ff8fb7", "Лёд": "#67dcef"}
THEMES = {
    "Тёмная": dict(card=(22, 22, 26), popup="#232329", text="#ececf1", dim="#8e8e99", ink="255,255,255"),
    "Полночь": dict(card=(6, 7, 12), popup="#11131c", text="#e8ebf7", dim="#7d829b", ink="160,180,255"),
    "Стекло": dict(card=(30, 32, 42), popup="#2a2c36", text="#ffffff", dim="#d3d6e2", ink="255,255,255"),
    "Светлая": dict(card=(250, 250, 252), popup="#ffffff", text="#1b1c22", dim="#6c6f7b", ink="0,0,0"),
}


def t():
    return THEMES.get(settings.values.get("theme"), THEMES["Тёмная"])


def accent():
    return ACCENTS.get(settings.values.get("accent"), "#8ab4ff")


def card():
    return QColor(*t()["card"], int(255 * settings.values.get("opacity", 96) / 100))


def is_glass():
    return settings.values.get("theme") == "Стекло"


def line():
    return QColor(*map(int, t()["ink"].split(",")), 28)


def qss():
    c, a = t(), accent()
    soft, hover, strong = (f"rgba({c['ink']},{n})" for n in (13, 28, 44))
    return f"""
QWidget {{ color: {c['text']}; font: 14px 'Segoe UI Variable', 'Segoe UI'; background: transparent; }}
QDialog, QMenu, QComboBox QAbstractItemView {{ background: {c['popup']}; }}
QToolTip {{ background: {c['popup']}; color: {c['text']}; border: none; padding: 6px; }}
QLabel#status {{ font-size: 15px; font-weight: 600; padding-left: 6px; }}
QLabel#title, QLabel#name {{ font-size: 14px; font-weight: 600; }}
QLabel#sub, QLabel#section {{ color: {c['dim']}; font-size: 12px; }}
QLabel#section {{ font-weight: 700; padding-top: 10px; }}
QLabel#big {{ font-size: 42px; font-weight: 300; }}
QLabel#mono {{ font-family: Consolas; color: {a}; }}
QLabel#demo {{ color: {a}; background: {soft}; border-radius: 7px; padding: 2px 7px;
  font-size: 10px; font-weight: 700; }}
QTextBrowser, QScrollArea, QListWidget {{ border: none; outline: none; }}
QFrame#card {{ background: {soft}; border-radius: 16px; border: 1px solid transparent; }}
QFrame#card:hover {{ background: {hover}; border-color: {a}; }}
QListWidget::item {{ padding: 9px 6px; border-radius: 10px; }}
QListWidget::item:hover {{ background: {soft}; }}
QListWidget::item:selected {{ background: {hover}; color: {c['text']}; }}
QLineEdit, QPlainTextEdit, QComboBox {{ background: {soft}; border: 1px solid transparent;
  border-radius: 13px; padding: 9px 12px; selection-background-color: {a}; }}
QLineEdit:hover, QComboBox:hover {{ background: {hover}; }}
QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {a}; }}
QPushButton {{ background: transparent; border: none; border-radius: 11px; padding: 7px 10px; }}
QPushButton:hover {{ background: {hover}; }}
QPushButton:pressed {{ background: {strong}; padding-top: 8px; padding-bottom: 6px; }}
QPushButton#chip {{ background: {soft}; border-radius: 14px; font-size: 12px; }}
QPushButton#chip:hover {{ background: {hover}; color: {a}; }}
QFrame#seg {{ background: {soft}; border-radius: 15px; }}
QPushButton#seg {{ border-radius: 11px; color: {c['dim']}; padding: 8px 4px; }}
QPushButton#seg:checked {{ background: {strong}; color: {c['text']}; font-weight: 600; }}
QTimeEdit {{ background: {soft}; border: none; border-radius: 13px; padding: 9px 12px; font-size: 22px; }}
QPushButton#tab {{ padding: 9px; color: {c['dim']}; }}
QPushButton#tab:checked {{ background: {hover}; color: {a}; font-weight: 600; }}
QPushButton#main, QPushButton#save, QPushButton[on="true"] {{ background: {a}; color: #111; font-weight: 600; }}
QCheckBox::indicator, QListWidget::indicator {{ width: 16px; height: 16px; border-radius: 5px; background: {strong}; }}
QCheckBox::indicator:checked, QListWidget::indicator:checked {{ background: {a}; }}
QProgressBar {{ background: {soft}; border: none; border-radius: 9px; height: 20px; text-align: center; }}
QProgressBar::chunk {{ background: {strong}; border-radius: 9px; }}
QSlider::groove:horizontal {{ height: 5px; background: {hover}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {a}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 16px; margin: -6px 0; border-radius: 8px; background: {a}; }}
QScrollBar:vertical {{ width: 5px; background: transparent; }}
QScrollBar::handle:vertical {{ background: {strong}; border-radius: 2px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
"""


def apply():
    QApplication.instance().setStyleSheet(qss())
    for widget in QApplication.allWidgets():
        widget.update()
