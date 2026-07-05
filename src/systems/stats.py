"""Pet stats: affection and hunger, persisted to data/stats.json.

- affection: starts 50, range [-10, 100]
- hunger:    starts 100 (100 = full, 0 = starving), range [0, 100]

A QObject so the UI panel can react to `changed` signals. Values are clamped
on every mutation and saved to disk after each change.
"""
from __future__ import annotations
import json

from PyQt6.QtCore import QObject, pyqtSignal

from ..utils.paths import get_data_path

AFFECTION_MIN, AFFECTION_MAX = -10, 100
AFFECTION_DEFAULT = 50
HUNGER_MIN, HUNGER_MAX = 0, 100


def _clamp(value: float, lo: float, hi: float) -> int:
    return int(max(lo, min(hi, value)))


class PetStats(QObject):
    changed = pyqtSignal()  # emitted whenever affection or hunger changes

    def __init__(self, parent=None):
        super().__init__(parent)
        self._affection = AFFECTION_DEFAULT
        self._hunger = HUNGER_MAX
        self._load()

    @property
    def affection(self) -> int:
        return self._affection

    @property
    def hunger(self) -> int:
        return self._hunger

    # --- Mutations (all clamp, save, and emit changed) ---

    def add_affection(self, delta: int) -> None:
        self._affection = _clamp(self._affection + delta, AFFECTION_MIN, AFFECTION_MAX)
        self._save()
        self.changed.emit()

    def add_hunger(self, delta: int) -> None:
        self._hunger = _clamp(self._hunger + delta, HUNGER_MIN, HUNGER_MAX)
        self._save()
        self.changed.emit()

    @property
    def is_full(self) -> bool:
        return self._hunger >= HUNGER_MAX

    @property
    def is_starving(self) -> bool:
        return self._hunger <= HUNGER_MIN

    # --- Persistence ---

    def _path(self):
        return get_data_path() / "stats.json"

    def _load(self) -> None:
        try:
            with open(self._path(), "r", encoding="utf-8") as f:
                data = json.load(f)
            self._affection = _clamp(data.get("affection", AFFECTION_DEFAULT), AFFECTION_MIN, AFFECTION_MAX)
            self._hunger = _clamp(data.get("hunger", HUNGER_MAX), HUNGER_MIN, HUNGER_MAX)
        except (OSError, json.JSONDecodeError):
            pass  # keep defaults

    def _save(self) -> None:
        try:
            with open(self._path(), "w", encoding="utf-8") as f:
                json.dump({"affection": self._affection, "hunger": self._hunger}, f)
        except OSError:
            pass
