"""Feeding controller: the Phase 3 behavior brain.

Owns PetStats and timers per the demo spec:
- hunger decay   : every `decay_interval_ms`, hunger -= `decay_amount`;
                   paused while eating (a "meal" is one forage cycle).
- forage         : when hunger < `forage_threshold` (default 60), scan for
                   edible files; if none found, retry every `forage_interval_ms`.
                   Eating this meal stops as soon as hunger >= `eat_until`
                   (default 90) or the queue empties.
- low-hunger penalty: crossing under 40 costs `low_penalty` affection once;
                   crossing under 20 costs another `low_penalty` once. Reset
                   when hunger climbs back above the corresponding threshold.
- forage reward  : one +`forage_reward` affection per meal that successfully
                   raised hunger from below `forage_threshold` to `eat_until`.

When food is found it is eaten one file at a time:
  empty file        -> +10 hunger, no LLM
  file with content -> FoodJudgeWorker decides hunger/affection + a comment
Eating stops when the queue empties or hunger reaches `eat_until`.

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
BASE_FOOD_HUNGER = 20   # every non-empty file grants at least this much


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
        # Track whether the "under 40 / under 20" penalties have already been
        # paid for the current dip. Reset when hunger climbs back above.
        self._penalty_lt40_paid = self._stats.hunger < 40
        self._penalty_lt20_paid = self._stats.hunger < 20
        self._load_settings()

        self._decay_timer = QTimer(self)
        self._decay_timer.timeout.connect(self._on_decay)

        self._forage_timer = QTimer(self)
        self._forage_timer.timeout.connect(self._forage)

    def attach_pet(self, pet):
        """Give the controller the pet window so it can walk to file icons."""
        self._pet = pet

    def _load_settings(self):
        cfg = load_config()
        fe = cfg.get("file_eater", {})
        self._enabled = fe.get("enabled", True)
        self._scan_paths = fe.get("scan_paths", [])
        self._forage_threshold = fe.get("forage_threshold", 60)
        self._eat_until = fe.get("eat_until", 90)
        # Demo spec: LLM taste judging is optional. When disabled, every
        # non-empty file is a plain +BASE_FOOD_HUNGER meal with no buff and
        # no comment (the LLM is never contacted for food).
        self._enable_judge = fe.get("enable_judge", True)
        self._decay_amount = fe.get("decay_amount", 1)
        self._decay_interval = fe.get("decay_interval_ms", 30000)
        self._forage_interval = fe.get("forage_interval_ms", 30000)
        self._low_penalty = fe.get("low_hunger_penalty", 2)
        self._forage_reward = fe.get("forage_reward", 1)
        # Beyond this fraction of the primary screen's width, we teleport
        # (disappear/appear) instead of walking. Demo spec: "远则消失+出现".
        self._teleport_ratio = fe.get("teleport_ratio", 0.30)

    def start(self):
        if not self._enabled:
            return
        self._decay_timer.start(self._decay_interval)
        self._forage_timer.start(self._forage_interval)

    def stop(self):
        self._decay_timer.stop()
        self._forage_timer.stop()

    def reload_config(self):
        was_running = self._decay_timer.isActive()
        self.stop()
        self._load_settings()
        if was_running or self._enabled:
            self.start()

    # --- Hunger decay & low-hunger affection penalties ---

    def _on_decay(self):
        # Pause hunger decay while actively eating: otherwise hunger keeps
        # ticking down during the (multi-second) LLM judging, and a pet that
        # just reached 90 would drop to 89 and immediately forage again.
        if self._eating:
            return
        if self._stats.hunger > 0:
            self._stats.add_hunger(-self._decay_amount)
        self._check_low_hunger_penalty()
        if self._stats.hunger < self._forage_threshold and not self._eating:
            self._forage()

    def _check_low_hunger_penalty(self):
        """Pay the -N affection charge once when hunger dips under 40 / 20.

        Resets when hunger climbs back above the threshold so the next dip
        pays again. Documented behavior: 40 costs one, 20 costs another.
        """
        h = self._stats.hunger
        if h < 40 and not self._penalty_lt40_paid:
            self._stats.add_affection(-self._low_penalty)
            self._penalty_lt40_paid = True
        elif h >= 40 and self._penalty_lt40_paid:
            self._penalty_lt40_paid = False
        if h < 20 and not self._penalty_lt20_paid:
            self._stats.add_affection(-self._low_penalty)
            self._penalty_lt20_paid = True
        elif h >= 20 and self._penalty_lt20_paid:
            self._penalty_lt20_paid = False

    # --- Foraging ---

    def _reached_eat_until(self) -> bool:
        return self._stats.hunger >= self._eat_until

    def forage_now(self):
        """Manual trigger from the right-click menu: scan and eat regardless of
        the hunger threshold (but still stop when full)."""
        if self._eating or self._reached_eat_until():
            return
        found = file_eater.scan(self._scan_paths)
        self._found_food_recently = bool(found)
        if found:
            self._begin_eating(found)
        else:
            self.comment.emit("（没找到吃的…）")

    def _forage(self):
        if self._eating or self._reached_eat_until():
            return
        if self._stats.hunger >= self._forage_threshold:
            return
        found = file_eater.scan(self._scan_paths)
        self._found_food_recently = bool(found)
        if found:
            self._begin_eating(found)

    def _begin_eating(self, found: list[Path]):
        # Remember where to return to after the whole meal.
        if self._pet is not None and self._home is None:
            self._home = (self._pet.x(), self._pet.y())
        # Remember whether this meal started from hungry, so we can grant the
        # once-per-successful-forage affection reward at the end.
        self._meal_started_hungry = self._stats.hunger < self._forage_threshold
        # Demo spec: one forage cycle only calls the LLM judge once, on the
        # first non-empty file it eats. Reset the flag at the start of each
        # meal.
        self._judged_this_meal = False
        self._queue = found
        self._eat_next()

    # --- Eating one file at a time (walk to its icon, eat, then next) ---

    def _eat_next(self):
        if self._reached_eat_until() or not self._queue:
            self._finish_meal()
            return

        path = self._queue.pop(0)
        # If we can locate the icon and have a pet, go there first — walk
        # when close, teleport when far.
        pos = desktop_icons.locate(path.name) if self._pet is not None else None
        if pos is not None:
            self._eating = True
            self._travel_to(pos[0], pos[1], lambda p=path: self._bite(p))
        else:
            # No icon / no pet: eat in place.
            self._bite(path)

    def _teleport_threshold_px(self) -> int:
        from PyQt6.QtWidgets import QApplication
        try:
            screen = QApplication.primaryScreen()
            if screen is None:
                return 500
            return int(screen.geometry().width() * self._teleport_ratio)
        except Exception:  # noqa: BLE001
            return 500

    def _travel_to(self, target_x: int, target_y: int, on_arrive):
        """Walk if close, teleport (disappear -> appear) if far."""
        pet = self._pet
        if pet is None:
            if on_arrive:
                on_arrive()
            return
        dist = pet.screen_distance(target_x, target_y)
        if dist > self._teleport_threshold_px():
            pet.teleport_to(target_x, target_y, on_arrive)
        else:
            pet.walk_to(target_x, target_y, on_arrive)

    def _bite(self, path: Path):
        food = file_eater.read_food(path)
        if food.is_empty:
            # Empty file: never judged, just a small +hunger snack.
            self._apply_and_consume(path, EMPTY_FILE_HUNGER, 0, "（空的…）")
            return
        # Non-empty file. LLM judging is (a) optional via config and (b) only
        # invoked once per forage cycle — the rest are plain base meals.
        if not self._enable_judge or self._judged_this_meal:
            self._apply_and_consume(path, BASE_FOOD_HUNGER, 0, None)
            return
        self._judged_this_meal = True
        self._eating = True
        self.eat_started.emit()
        self._judge = FoodJudgeWorker(path.name, food.content, self)
        self._judge.judged.connect(lambda j, p=path: self._on_judged(p, j))
        self._judge.failed.connect(lambda _e, p=path: self._on_judge_failed(p))
        self._judge.start()

    def _finish_meal(self):
        self._eating = False
        self._found_food_recently = False
        # One-time affection reward when the meal successfully lifted hunger
        # from below the forage threshold to at least eat_until.
        if getattr(self, "_meal_started_hungry", False) and self._reached_eat_until():
            if self._forage_reward:
                self._stats.add_affection(self._forage_reward)
        self._meal_started_hungry = False
        # Return to the home position; walk if close, teleport if far.
        if self._pet is not None and self._home is not None:
            hx, hy = self._home
            self._home = None
            # _home is a Qt window top-left; travel target is a foot point
            # (physical pixels via ClientToScreen). Convert the top-left back
            # to a foot point in physical pixels for symmetric handling.
            from PyQt6.QtWidgets import QApplication
            ratio = QApplication.primaryScreen().devicePixelRatio() or 1.0
            foot_x = int((hx + self._pet.width() // 2) * ratio)
            foot_y = int((hy + self._pet.height()) * ratio)
            self._travel_to(foot_x, foot_y, self._pet.resume_after_errand)

    def _on_judged(self, path: Path, j: Judgement):
        self.comment.emit(j.comment)
        # j.hunger is a delta on top of the base 20-hunger meal (spec: max
        # +5 bonus, max -10 penalty).
        self._apply_and_consume(path, BASE_FOOD_HUNGER + j.hunger, j.affection, None)

    def _on_judge_failed(self, path: Path):
        # LLM unreachable: still count the meal as a plain base snack.
        self._apply_and_consume(path, BASE_FOOD_HUNGER, 0, "唔…")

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
