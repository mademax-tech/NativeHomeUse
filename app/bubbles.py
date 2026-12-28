"""Чат с закруглёнными пузырями сообщений."""
from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

import theme


class Chat(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        self.rows = QVBoxLayout(content)
        self.rows.setContentsMargins(0, 2, 6, 2)
        self.rows.setSpacing(6)
        self.rows.setAlignment(Qt.AlignTop)
        self.setWidget(content)
        self.height_needed = 0

    def show_log(self, log):
        while self.rows.count():
            old = self.rows.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        light = theme.t()["ink"] == "0,0,0"
        total = 4
        for who, words in log[-10:]:
            mine = who == "ВЫ"
            bubble = QLabel(words.strip())
            bubble.setTextFormat(Qt.PlainText)
            bubble.setWordWrap(True)
            bubble.setTextInteractionFlags(Qt.TextSelectableByMouse)
            back = theme.accent() if mine else ("#e7e8ee" if light else "rgba(255,255,255,22)")
            corner = "border-bottom-right-radius" if mine else "border-bottom-left-radius"
            bubble.setStyleSheet(
                f"background: {back}; color: {'#111111' if mine else theme.t()['text']};"
                f"border-radius: 18px; {corner}: 5px; padding: 9px 14px;")
            bubble.ensurePolished()
            text = bubble.fontMetrics().boundingRect(
                QRect(0, 0, 340, 10000), Qt.TextWordWrap, bubble.text())
            width = max(46, min(380, text.width() + 34))
            bubble.setFixedWidth(width)
            height = max(38, bubble.heightForWidth(width))
            bubble.setFixedHeight(height)
            row = QWidget()
            row.setFixedHeight(height)
            line = QHBoxLayout(row)
            line.setContentsMargins(0, 0, 0, 0)
            if mine:
                line.addStretch()
            line.addWidget(bubble)
            if not mine:
                line.addStretch()
            self.rows.addWidget(row)
            total += height + 6
        self.height_needed = total if log else 0
        QTimer.singleShot(0, lambda: self.verticalScrollBar().setValue(
            self.verticalScrollBar().maximum()))