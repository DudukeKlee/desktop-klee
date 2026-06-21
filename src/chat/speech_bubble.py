"""Speech bubble that floats above the pet and shows only the pet's words.

Frameless, non-focusable, auto-sizes to the text, and follows the pet.
"""
from __future__ import annotations

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont


CONTENT_WIDTH = 240  # text wrap width in px


class SpeechBubble(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._pet_x = 0
        self._pet_y = 0
        self._pet_w = 0
        self._setup_ui()

    def _setup_ui(self):
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self._container = QWidget(self)
        self._container.setObjectName("bubble")
        self._container.setStyleSheet(
            "#bubble {"
            "  background-color: rgba(255, 255, 255, 238);"
            "  border: 2px solid #e89bb0;"
            "  border-radius: 14px;"
            "}"
        )
        outer.addWidget(self._container)

        inner = QVBoxLayout(self._container)
        inner.setContentsMargins(12, 9, 12, 9)
        inner.setSpacing(3)

        self._name_label = QLabel("")
        self._name_label.setStyleSheet("color: #d6597a; font-weight: bold; border: none;")
        self._name_label.setFont(QFont("Microsoft YaHei", 9))
        inner.addWidget(self._name_label)

        self._text_label = QLabel("")
        self._text_label.setWordWrap(True)
        self._text_label.setFixedWidth(CONTENT_WIDTH)
        self._text_label.setStyleSheet("color: #333; border: none;")
        self._text_label.setFont(QFont("Microsoft YaHei", 10))
        inner.addWidget(self._text_label)

    def set_name(self, name: str):
        self._name_label.setText(name)

    def set_text(self, text: str):
        self._text_label.setText(text or "…")
        self.adjustSize()
        self._reposition()
        if not self.isVisible():
            self.show()
        self.raise_()

    def follow(self, pet_x: int, pet_y: int, pet_w: int):
        self._pet_x, self._pet_y, self._pet_w = pet_x, pet_y, pet_w
        if self.isVisible():
            self._reposition()

    def _reposition(self):
        x = self._pet_x + self._pet_w // 2 - self.width() // 2
        y = self._pet_y - self.height() - 6
        if y < 6:
            y = self._pet_y + 6
        x = max(6, x)
        self.move(x, y)
