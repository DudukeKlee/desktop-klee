"""Generate placeholder sprite sheets for testing.
Run this once to create assets/sprites/*.png files.
"""
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QImage, QPainter, QColor, QPixmap
from PyQt6.QtCore import Qt
from pathlib import Path
import sys

FRAME_SIZE = 64
SCALE = 1  # sprites are natively 64x64

# Simple pixel character palette
SKIN = QColor(255, 220, 185)
HAIR = QColor(80, 60, 120)
SHIRT = QColor(100, 180, 255)
PANTS = QColor(60, 60, 100)
EYES = QColor(40, 40, 60)
MOUTH = QColor(200, 100, 100)
BG = QColor(0, 0, 0, 0)


def draw_base_body(painter: QPainter, offset_y: int = 0):
    """Draw a simple pixel person centered in 64x64."""
    # Hair
    painter.fillRect(22, 8 + offset_y, 20, 12, HAIR)
    # Head
    painter.fillRect(24, 14 + offset_y, 16, 16, SKIN)
    # Eyes
    painter.fillRect(28, 20 + offset_y, 4, 4, EYES)
    painter.fillRect(36, 20 + offset_y, 4, 4, EYES)
    # Mouth
    painter.fillRect(30, 26 + offset_y, 4, 2, MOUTH)
    # Body
    painter.fillRect(24, 30 + offset_y, 16, 16, SHIRT)
    # Arms
    painter.fillRect(18, 32 + offset_y, 6, 12, SHIRT)
    painter.fillRect(40, 32 + offset_y, 6, 12, SHIRT)
    # Legs
    painter.fillRect(26, 46 + offset_y, 6, 10, PANTS)
    painter.fillRect(34, 46 + offset_y, 6, 10, PANTS)


def generate_idle_sheet(output_path: Path):
    """4-frame idle animation: subtle breathing motion."""
    frames = 4
    img = QImage(FRAME_SIZE * frames, FRAME_SIZE, QImage.Format.Format_ARGB32)
    img.fill(BG)
    painter = QPainter(img)

    offsets = [0, -1, 0, -1]
    for i, dy in enumerate(offsets):
        painter.save()
        painter.translate(i * FRAME_SIZE, 0)
        draw_base_body(painter, dy)
        # Blink on frame 2
        if i == 2:
            painter.fillRect(28, 20 + dy, 4, 2, SKIN)
            painter.fillRect(36, 20 + dy, 4, 2, SKIN)
        painter.restore()

    painter.end()
    img.save(str(output_path))


def generate_walk_sheet(output_path: Path):
    """4-frame walk animation: legs move alternately."""
    frames = 4
    img = QImage(FRAME_SIZE * frames, FRAME_SIZE, QImage.Format.Format_ARGB32)
    img.fill(BG)
    painter = QPainter(img)

    leg_offsets = [
        [(26, 46, 6, 10), (34, 46, 6, 10)],  # neutral
        [(24, 46, 6, 10), (36, 46, 6, 10)],  # spread
        [(26, 46, 6, 10), (34, 46, 6, 10)],  # neutral
        [(28, 46, 6, 10), (32, 46, 6, 10)],  # together
    ]

    for i in range(frames):
        painter.save()
        painter.translate(i * FRAME_SIZE, 0)
        # Hair
        painter.fillRect(22, 8, 20, 12, HAIR)
        # Head
        painter.fillRect(24, 14, 16, 16, SKIN)
        # Eyes
        painter.fillRect(28, 20, 4, 4, EYES)
        painter.fillRect(36, 20, 4, 4, EYES)
        # Mouth
        painter.fillRect(30, 26, 4, 2, MOUTH)
        # Body
        painter.fillRect(24, 30, 16, 16, SHIRT)
        # Arms (swing)
        arm_swing = [-2, 0, 2, 0][i]
        painter.fillRect(18, 32 + arm_swing, 6, 12, SHIRT)
        painter.fillRect(40, 32 - arm_swing, 6, 12, SHIRT)
        # Legs
        for rect in leg_offsets[i]:
            painter.fillRect(*rect, PANTS)
        painter.restore()

    painter.end()
    img.save(str(output_path))


def main():
    app = QApplication(sys.argv)
    sprites_dir = Path(__file__).parent.parent / "assets" / "sprites"
    sprites_dir.mkdir(parents=True, exist_ok=True)

    generate_idle_sheet(sprites_dir / "idle.png")
    generate_walk_sheet(sprites_dir / "walk.png")
    print(f"Generated sprites in {sprites_dir}")


if __name__ == "__main__":
    main()
