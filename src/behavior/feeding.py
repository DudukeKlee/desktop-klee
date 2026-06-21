"""Feeding controller: the Phase 3 behavior brain.

Owns PetStats and three timers:
- hunger decay   : every `decay_interval_ms`, hunger -= `decay_amount`
- forage         : when hunger < `forage_threshold`, scan for edible files;
                   if none found, retry every `forage_interval_ms`
- starvation     : when hunger == 0 AND no food was found, affection drops
                   `starve_penalty` every `starve_interval_ms`

When food is found it is eaten one file at a time:
  empty file        -> +10 hunger, no LLM
  file with content -> FoodJudgeWorker decides hunger/affection + a comment
Eating stops when the queue empties or hunger is full.

Signals let PetWindow play the eat animation and show the bubble comment.
"""
from __future__ import annotations
from pathlib import Path

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from ..systems.stats import PetStats
from ..systems import file_eater
from ..systems import desktop_icons
from ..systems.food_judge import FoodJudgeWorker, Judgement
from ..utils.config import load_config

EMPTY_FILE_HUNGER = 10


class FeedingController(QObject):
    # ask PetWindow to play the eat animation for one bite
    eat_started = pyqtSignal()
    # a short taste comment to show in the speech bubble
    comment = pyqtSignal(str)

    def __init__(self, stats: PetStats, parent=None):
        super().__init__(parent)
        self._stats = stats
        self._queue: list[Path] = []
        self._eating = False
        self._judge: FoodJudgeWorker | None = None
        self._found_food_recently = False
        self._pet = None          # set via attach_pet(); drives walk_to / home
        self._home = None         # (x, y) window pos to return to after eating
        self._load_settings()

        self._decay_timer = QTimer(self)
        self._decay_timer.timeout.connect(self._on_decay)

        self._forage_timer = QTimer(self)
        self._forage_timer.timeout.connect(self._forage)

        self._starve_timer = QTimer(self)
        self._starve_timer.timeout.connect(self._on_starve)

    def attach_pet(self, pet):
        """Give the controller the pet window so it can walk to file icons."""
        self._pet = pet

    def _load_settings(self):
        cfg = load_config()
        fe = cfg.get("file_eater", {})
        self._enabled = fe.get("enabled", True)
        self._scan_paths = fe.get("scan_paths", [])
        self._forage_threshold = fe.get("forage_threshold", 60)
        self._decay_amount = fe.get("decay_amount", 1)
        self._decay_interval = fe.get("decay_interval_ms", 1000)
        self._forage_interval = fe.get("forage_interval_ms", 30000)
        self._starve_interval = fe.get("starve_interval_ms", 30000)
        self._starve_penalty = fe.get("starve_penalty", 5)

    def start(self):
        if not self._enabled:
            return
        self._decay_timer.start(self._decay_interval)
        self._forage_timer.start(self._forage_interval)

    def stop(self):
        self._decay_timer.stop()
        self._forage_timer.stop()
        self._starve_timer.stop()

    def reload_config(self):
        was_running = self._decay_timer.isActive()
        self.stop()
        self._load_settings()
        if was_running or self._enabled:
            self.start()

    # --- Hunger decay ---

    def _on_decay(self):
        # Pause hunger decay while actively eating: otherwise hunger keeps
        # ticking down during the (multi-second) LLM judging, and a pet that
        # just reached 100 would drop to 99 and immediately forage again.
        if self._eating:
            return
        if self._stats.hunger > 0:
            self._stats.add_hunger(-self._decay_amount)
        if self._stats.hunger < self._forage_threshold and not self._eating:
            self._forage()
        self._update_starve_timer()

    def _update_starve_timer(self):
        # Starve penalty only when fully empty AND no food is available to eat.
        should = self._stats.is_starving and not self._eating and not self._found_food_recently
        if should and not self._starve_timer.isActive():
            self._starve_timer.start(self._starve_interval)
        elif not should and self._starve_timer.isActive():
            self._starve_timer.stop()

    def _on_starve(self):
        self._stats.add_affection(-self._starve_penalty)

    # --- Foraging ---

    def forage_now(self):
        """Manual trigger from the right-click menu: scan and eat regardless of
        the hunger threshold (but still stop when full)."""
        if self._eating or self._stats.is_full:
            return
        found = file_eater.scan(self._scan_paths)
        self._found_food_recently = bool(found)
        if found:
            self._begin_eating(found)
        else:
            self.comment.emit("（没找到吃的…）")
        self._update_starve_timer()

    def _forage(self):
        if self._eating or self._stats.is_full:
            return
        if self._stats.hunger >= self._forage_threshold:
            return
        found = file_eater.scan(self._scan_paths)
        self._found_food_recently = bool(found)
        if found:
            self._begin_eating(found)
        self._update_starve_timer()

    def _begin_eating(self, found: list[Path]):
        # Remember where to return to after the whole meal.
        if self._pet is not None and self._home is None:
            self._home = (self._pet.x(), self._pet.y())
        self._queue = found
        self._eat_next()

    # --- Eating one file at a time (walk to its icon, eat, then next) ---

    def _eat_next(self):
        if self._stats.is_full or not self._queue:
            self._finish_meal()
            return

        path = self._queue.pop(0)
        # If we can locate the icon and have a pet, walk there first.
        pos = desktop_icons.locate(path.name) if self._pet is not None else None
        if pos is not None:
            self._eating = True
            self._pet.walk_to(pos[0], pos[1], lambda p=path: self._bite(p))
        else:
            # No icon / no pet: eat in place.
            self._bite(path)

    def _bite(self, path: Path):
        food = file_eater.read_food(path)
        if food.is_empty:
            self._apply_and_consume(path, EMPTY_FILE_HUNGER, 0, "（空的…）")
            return
        # Content file: ask the LLM to judge before consuming.
        self._eating = True
        self.eat_started.emit()
        self._judge = FoodJudgeWorker(path.name, food.content, self)
        self._judge.judged.connect(lambda j, p=path: self._on_judged(p, j))
        self._judge.failed.connect(lambda _e, p=path: self._on_judge_failed(p))
        self._judge.start()

    def _finish_meal(self):
        self._eating = False
        self._found_food_recently = False
        # Walk back to where we started, then resume wandering.
        if self._pet is not None and self._home is not None:
            hx, hy = self._home
            self._home = None
            self._pet.walk_to(hx, hy, self._pet.resume_after_errand)
        self._update_starve_timer()

    def _on_judged(self, path: Path, j: Judgement):
        self.comment.emit(j.comment)
        self._apply_and_consume(path, j.hunger, j.affection, None)

    def _on_judge_failed(self, path: Path):
        # Fall back to treating it like a plain snack; still consume it.
        self._apply_and_consume(path, EMPTY_FILE_HUNGER, 0, "唔…")

    def _apply_and_consume(self, path: Path, hunger: int, affection: int, comment):
        self._eating = True
        self.eat_started.emit()
        if comment:
            self.comment.emit(comment)
        file_eater.consume(path)
        if hunger:
            self._stats.add_hunger(hunger)
        if affection:
            self._stats.add_affection(affection)
        # Chain to the next bite after the eat animation has time to play.
        QTimer.singleShot(900, self._eat_next)
