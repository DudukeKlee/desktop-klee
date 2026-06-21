from PyQt6.QtGui import QPixmap, QImage
from pathlib import Path


class SpriteSheet:
    """Loads a sprite sheet and slices it into individual frames."""

    def __init__(self, path: str | Path, frame_width: int, frame_height: int):
        self._image = QImage(str(path))
        self._frame_width = frame_width
        self._frame_height = frame_height
        self._frames: list[QPixmap] = []
        self._slice()

    def _slice(self):
        cols = self._image.width() // self._frame_width
        rows = self._image.height() // self._frame_height
        for row in range(rows):
            row_frames = []
            for col in range(cols):
                x = col * self._frame_width
                y = row * self._frame_height
                cropped = self._image.copy(x, y, self._frame_width, self._frame_height)
                row_frames.append(QPixmap.fromImage(cropped))
            self._frames.append(row_frames)

    def frame(self, row: int, col: int) -> QPixmap:
        return self._frames[row][col]

    def row_frames(self, row: int) -> list[QPixmap]:
        return self._frames[row]

    def row_count(self) -> int:
        return len(self._frames)

    def col_count(self, row: int = 0) -> int:
        return len(self._frames[row]) if self._frames else 0
