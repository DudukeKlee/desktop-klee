"""A small panel anchored to the pet's top-right corner showing the pet's
precise affection and hunger values. It follows the pet as it moves, and can
itself be dragged to a new offset (the offset is then kept while following).
"""
from __future__ import annotations

from PyQt6.QtWidgets import QWidget, QLabel, QVBoxLayout
from PyQt6.QtCore import Qt, QPoint
from PyQt6.QtGui import QFont

from ..systems.stats import PetStats


class StatsPanel(QWidget):
    def __init__(self, stats: PetStats):
        super().__init__()
        self._stats = stats
        # Offset of the panel's top-left relative to the pet window's top-left.
        # Initialised to the pet's top-right corner on the first follow().
        self._offset = QPoint(0, 0)
        self._pet_pos = QPoint(0, 0)
        self._offset_ready = False

        self._dragging = False
        self._drag_start = QPoint()

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self._build()
        self._stats.changed.connect(self._refresh)
        self._refresh()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self._container = QWidget(self)
        self._container.setObjectName("panel")
        self._container.setStyleSheet(
            "#panel {"
            "  background-color: rgba(0, 0, 0, 175);"
            "  border: 2px solid #e89bb0;"
            "  border-radius: 10px;"
            "}"
        )
        outer.addWidget(self._container)

        inner = QVBoxLayout(self._container)
        inner.setContentsMargins(12, 8, 12, 8)
        inner.setSpacing(2)

        self._label = QLabel()
        self._label.setStyleSheet("color: white; border: none;")
        self._label.setFont(QFont("Consolas", 11))
        inner.addWidget(self._label)

    def _refresh(self):
        self._label.setText(
            f"好感度 {self._stats.affection:>4} / 100\n"
            f"饥饿值 {self._stats.hunger:>4} / 100"
        )
        self.adjustSize()
        self._reposition()
        if not self.isVisible():
            self.show()
        self.raise_()

    def follow(self, pet_x: int, pet_y: int, pet_w: int):
        """Anchor to the pet. First call sets the default top-right offset."""
        self._pet_pos = QPoint(pet_x, pet_y)
        if not self._offset_ready:
            # Default: just past the pet's right edge, near the top.
            self._offset = QPoint(pet_w - 10, 10)
            self._offset_ready = True
        self._reposition()

    def _reposition(self):
        self.move(self._pet_pos + self._offset)

    # --- Dragging the panel itself to change its offset ---

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._drag_start = event.pos()

    def mouseMoveEvent(self, event):
        if self._dragging:
            new_top_left = self.pos() + event.pos() - self._drag_start
            self.move(new_top_left)
            self._offset = new_top_left - self._pet_pos

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
