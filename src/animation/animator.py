from __future__ import annotations
from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from PyQt6.QtGui import QPixmap
from .animation_data import AnimationData


class Animator(QObject):
    """Timer-driven sprite animation playback."""

    frame_changed = pyqtSignal(QPixmap)
    animation_finished = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._advance)
        self._frames: list[QPixmap] = []
        self._current_anim: AnimationData | None = None
        self._frame_index: int = 0
        self._plays_done: int = 0

    def play(self, anim: AnimationData, frames: list[QPixmap]):
        self._current_anim = anim
        self._frames = frames
        self._frame_index = 0
        self._plays_done = 0
        self._timer.start(1000 // anim.fps)
        if frames:
            self.frame_changed.emit(frames[0])

    def stop(self):
        self._timer.stop()

    def _advance(self):
        if not self._frames or not self._current_anim:
            return
        self._frame_index += 1
        if self._frame_index >= len(self._frames):
            if self._current_anim.loop:
                self._frame_index = 0
            else:
                self._plays_done += 1
                if self._plays_done < self._current_anim.repeat:
                    # Play through again
                    self._frame_index = 0
                else:
                    self._frame_index = len(self._frames) - 1
                    self._timer.stop()
                    self.animation_finished.emit(self._current_anim.name)
                    return
        self.frame_changed.emit(self._frames[self._frame_index])

    @property
    def current_animation_name(self) -> str:
        return self._current_anim.name if self._current_anim else ""
