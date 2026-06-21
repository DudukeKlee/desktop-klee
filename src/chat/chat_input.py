"""Draggable chat input window with a close button.

Independent movable window where the player types. Emits send_message(str).
Has its own title bar for dragging and an X to close.
"""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton, QLabel,
)
from PyQt6.QtCore import Qt, QPoint, pyqtSignal
from PyQt6.QtGui import QFont


class ChatInput(QWidget):
    send_message = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._drag_pos: QPoint | None = None
        self._setup_ui()

    def _setup_ui(self):
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(320)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        container = QWidget(self)
        container.setObjectName("inputbox")
        container.setStyleSheet(
            "#inputbox {"
            "  background-color: rgba(255, 255, 255, 245);"
            "  border: 2px solid #e89bb0;"
            "  border-radius: 12px;"
            "}"
        )
        outer.addWidget(container)

        layout = QVBoxLayout(container)
        layout.setContentsMargins(8, 6, 8, 8)
        layout.setSpacing(6)

        # Title bar (drag handle + close)
        title_row = QHBoxLayout()
        title_row.setSpacing(4)
        self._title = QLabel("和我聊天")
        self._title.setStyleSheet("color: #d6597a; font-weight: bold; border: none;")
        self._title.setFont(QFont("Microsoft YaHei", 9))
        title_row.addWidget(self._title, 1)

        close_btn = QPushButton("✕")
        close_btn.setFixedSize(20, 20)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet(
            "QPushButton {"
            "  background: transparent; color: #999; border: none;"
            "  font-weight: bold; font-size: 13px;"
            "}"
            "QPushButton:hover { color: #d6597a; }"
        )
        close_btn.clicked.connect(self.hide)
        title_row.addWidget(close_btn)
        layout.addLayout(title_row)

        # Input row
        input_row = QHBoxLayout()
        input_row.setSpacing(6)
        self._input = QLineEdit()
        self._input.setPlaceholderText("说点什么...")
        self._input.setStyleSheet(
            "QLineEdit {"
            "  background: #fff; border: 1px solid #e89bb0;"
            "  border-radius: 10px; padding: 5px 10px; color: #333;"
            "}"
        )
        self._input.returnPressed.connect(self._emit_send)
        input_row.addWidget(self._input, 1)

        self._send_btn = QPushButton("发送")
        self._send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._send_btn.setStyleSheet(
            "QPushButton {"
            "  background: #e89bb0; color: white; border: none;"
            "  border-radius: 10px; padding: 5px 14px;"
            "}"
            "QPushButton:hover { background: #d6597a; }"
            "QPushButton:disabled { background: #ccc; }"
        )
        self._send_btn.clicked.connect(self._emit_send)
        input_row.addWidget(self._send_btn)
        layout.addLayout(input_row)

        self._title_bar = self._title  # for drag hit-testing reference

    def set_title(self, name: str):
        self._title.setText(f"和{name}聊天")

    def set_busy(self, busy: bool):
        self._send_btn.setEnabled(not busy)
        self._input.setEnabled(not busy)
        if not busy:
            self._input.setFocus()

    def _emit_send(self):
        text = self._input.text().strip()
        if not text:
            return
        self._input.clear()
        self.send_message.emit(text)

    def show_at(self, x: int, y: int):
        self.move(max(0, x), max(0, y))
        self.show()
        self.raise_()
        self.activateWindow()
        self._input.setFocus()

    # --- Dragging via the top area of the window ---

    def mousePressEvent(self, event):
        # Only start a drag when grabbing the title strip (top ~28px)
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() < 30:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(event)
