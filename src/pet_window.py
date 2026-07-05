from __future__ import annotations
import random
from enum import Enum

from PyQt6.QtWidgets import QWidget, QMenu
from PyQt6.QtCore import Qt, QPoint, QTimer, QSize
from PyQt6.QtGui import QPainter, QPixmap

from .animation.animator import Animator
from .animation.animation_data import (
    ANIMATION_STATES, FRAME_WIDTH, FRAME_HEIGHT,
)
from .animation.sprite_sheet import SpriteSheet
from .chat.chat_bubble import ChatController
from .systems.stats import PetStats
from .behavior.feeding import FeedingController
from .ui.stats_panel import StatsPanel
from .utils.config import get_pet_config
from .utils.paths import get_assets_path


class PetState(Enum):
    IDLE = "idle"
    WALKING = "walking"
    EATING = "eating"


class PetWindow(QWidget):
    def __init__(self):
        super().__init__()
        self._config = get_pet_config()
        self._scale = self._config.get("sprite_scale", 1)
        self._walk_speed = self._config.get("walk_speed", 2)

        self._setup_window()
        self._load_animations()
        self._setup_state()
        self._setup_drag()
        self._setup_chat()
        self._setup_feeding()

    def _setup_feeding(self):
        self._stats = PetStats(self)
        # ChatController was created before stats existed; hand them in now so
        # the affection-tier prompt selector has a source.
        if hasattr(self, "_chat"):
            self._chat.attach_stats(self._stats)
        self._panel = StatsPanel(self._stats)
        self._panel.follow(self.x(), self.y(), self.width())
        self._panel.show()

        self._feeding = FeedingController(self._stats, self)
        self._feeding.attach_pet(self)
        self._feeding.eat_started.connect(self._feed)
        self._feeding.comment.connect(self._show_comment)
        self._feeding.start()

    def resume_after_errand(self):
        """Called once the pet has walked back home after a meal."""
        self._state = PetState.IDLE
        self._play_animation("idle")
        if getattr(self, "_wander", True) and not self._state_timer.isActive():
            self._schedule_next_switch()

    def _show_comment(self, text: str):
        # Route the eating comment through the chat speech bubble.
        if hasattr(self, "_chat") and text:
            self._chat.follow(self.x(), self.y(), self.width())
            self._chat.say(text)
            QTimer.singleShot(3000, self._chat.hide_bubble)

    def _setup_chat(self):
        self._chat = ChatController()
        self._chat.response_ready.connect(self._on_chat_response)

    def _setup_window(self):
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(FRAME_WIDTH * self._scale, FRAME_HEIGHT * self._scale)
        self._move_to_default_position()

    def _move_to_default_position(self):
        from PyQt6.QtWidgets import QApplication
        screen = QApplication.primaryScreen().geometry()
        x = screen.width() // 2 - self.width() // 2
        y = screen.height() - self.height() - 80
        self.move(x, y)

    def _load_animations(self):
        self._animator = Animator(self)
        self._animator.frame_changed.connect(self._on_frame_changed)
        self._animator.animation_finished.connect(self._on_animation_finished)
        self._current_pixmap: QPixmap | None = None

        processed_dir = get_assets_path() / "sprites" / "processed"
        self._anim_frames: dict[str, list[QPixmap]] = {}

        for name, anim in ANIMATION_STATES.items():
            sprite_path = processed_dir / f"{name}.png"
            if sprite_path.exists():
                sheet = SpriteSheet(sprite_path, FRAME_WIDTH, FRAME_HEIGHT)
                self._anim_frames[name] = sheet.row_frames(0)

    def _setup_state(self):
        self._state = PetState.IDLE
        self._walk_direction = 1
        self._wander = self._config.get("wander", True)

        self._state_timer = QTimer(self)
        self._state_timer.timeout.connect(self._switch_state)

        self._walk_timer = QTimer(self)
        self._walk_timer.timeout.connect(self._walk_step)
        self._walk_timer.setInterval(30)

        # Special-idle ticker: every 30s, 50% chance the pet plays either
        # idle_turn or idle_look (spec). Only fires while the pet is in the
        # plain idle state; walk / eat / teleport suppress it.
        self._special_idle_timer = QTimer(self)
        self._special_idle_timer.setInterval(
            int(self._config.get("special_idle_interval_ms", 30000))
        )
        self._special_idle_timer.timeout.connect(self._maybe_special_idle)
        self._special_idle_timer.start()

        self._play_animation("idle")
        if self._wander:
            self._schedule_next_switch()

    def _setup_drag(self):
        self._dragging = False
        self._drag_offset = QPoint()

        # Directed walk (walk to a file icon and back) state
        self._goto_timer = QTimer(self)
        self._goto_timer.setInterval(16)
        self._goto_timer.timeout.connect(self._goto_step)
        self._goto_target = None
        self._goto_callback = None
        self._goto_anim = None

        # Teleport (disappear -> jump -> appear) state
        self._teleport_pending = None  # (target_x, target_y, callback)

    def _schedule_next_switch(self):
        if self._state == PetState.IDLE:
            lo, hi = self._config.get("idle_duration_range", [5, 15])
        else:
            lo, hi = self._config.get("walk_duration_range", [3, 8])
        delay = random.randint(lo, hi) * 1000
        self._state_timer.start(delay)

    def _switch_state(self):
        self._state_timer.stop()
        # Don't interrupt a one-shot eating animation
        if self._state == PetState.EATING:
            self._schedule_next_switch()
            return

        if self._state == PetState.IDLE:
            self._state = PetState.WALKING
            self._walk_direction = random.choice([-1, 1])
            self._walk_timer.start()
            self._play_animation("run_right" if self._walk_direction == 1 else "run_left")
        else:
            self._state = PetState.IDLE
            self._walk_timer.stop()
            self._play_animation("idle")
        self._schedule_next_switch()

    def _walk_step(self):
        from PyQt6.QtWidgets import QApplication
        screen = QApplication.primaryScreen().geometry()
        new_x = self.x() + self._walk_direction * self._walk_speed
        if new_x <= 0 or new_x >= screen.width() - self.width():
            self._walk_direction *= -1
            new_x = self.x() + self._walk_direction * self._walk_speed
            self._play_animation("run_right" if self._walk_direction == 1 else "run_left")
        self.move(new_x, self.y())
        self._notify_chat_follow()

    def _notify_chat_follow(self):
        if hasattr(self, "_chat"):
            self._chat.follow(self.x(), self.y(), self.width())
        if hasattr(self, "_panel"):
            self._panel.follow(self.x(), self.y(), self.width())

    # --- Directed walk: go to a screen point, then call on_arrive ---

    def walk_to(self, target_x: int, target_y: int, on_arrive):
        """Walk so the pet's center bottom reaches (target_x, target_y).

        The target comes from desktop_icons, which reports *physical* pixels
        (Win32 ClientToScreen). Qt geometry is in *logical* pixels, so on a
        scaled display (e.g. 150%) we must divide by the device pixel ratio —
        otherwise the pet overshoots toward the bottom-right by that factor.
        """
        from PyQt6.QtWidgets import QApplication
        ratio = QApplication.primaryScreen().devicePixelRatio()
        if ratio and ratio != 1.0:
            target_x = int(target_x / ratio)
            target_y = int(target_y / ratio)
        # Pause autonomous wandering while on an errand.
        self._state_timer.stop()
        self._walk_timer.stop()
        # Convert the desired foot point to a window top-left.
        tx = int(target_x - self.width() // 2)
        ty = int(target_y - self.height())
        self._goto_target = (tx, ty)
        self._goto_callback = on_arrive
        self._goto_anim = None
        self._state = PetState.WALKING
        self._goto_timer.start()

    def teleport_to(self, target_x: int, target_y: int, on_arrive):
        """Long-distance move: play disappear, snap position, play appear.

        Target is in physical pixels (same convention as walk_to). The
        callback runs once the appear animation ends.
        """
        from PyQt6.QtWidgets import QApplication
        ratio = QApplication.primaryScreen().devicePixelRatio()
        if ratio and ratio != 1.0:
            target_x = int(target_x / ratio)
            target_y = int(target_y / ratio)
        tx = int(target_x - self.width() // 2)
        ty = int(target_y - self.height())

        # Pause wandering/walking while teleporting.
        self._state_timer.stop()
        self._walk_timer.stop()
        self._goto_timer.stop()

        # If the disappear/appear sprites are missing, degrade to an instant jump.
        if "disappear" not in self._anim_frames or "appear" not in self._anim_frames:
            self.move(tx, ty)
            self._notify_chat_follow()
            self._state = PetState.IDLE
            self._play_animation("idle")
            if on_arrive:
                on_arrive()
            return

        self._teleport_pending = (tx, ty, on_arrive)
        self._state = PetState.EATING  # borrow "busy" state so wander won't fire
        self._play_animation("disappear")

    def screen_distance(self, target_x: int, target_y: int) -> int:
        """Return the horizontal pixel distance from the pet to a physical
        target point (in logical pixels)."""
        from PyQt6.QtWidgets import QApplication
        ratio = QApplication.primaryScreen().devicePixelRatio()
        if ratio and ratio != 1.0:
            target_x = int(target_x / ratio)
        pet_center_x = self.x() + self.width() // 2
        return abs(target_x - pet_center_x)

    def _goto_step(self):
        if self._goto_target is None:
            self._goto_timer.stop()
            return
        tx, ty = self._goto_target
        cx, cy = self.x(), self.y()
        step = max(1, self._walk_speed)
        dx = tx - cx
        dy = ty - cy
        if abs(dx) <= step and abs(dy) <= step:
            self.move(tx, ty)
            self._notify_chat_follow()
            self._goto_timer.stop()
            self._goto_target = None
            cb, self._goto_callback = self._goto_callback, None
            if cb:
                cb()
            return
        nx = cx + (step if dx > 0 else -step) if abs(dx) > step else tx
        ny = cy + (step if dy > 0 else -step) if abs(dy) > step else ty
        # Only (re)start the walk animation when the facing direction changes;
        # calling _play_animation every tick would reset it to frame 0 each
        # time and freeze the sprite on its first frame.
        want = "run_right" if dx >= 0 else "run_left"
        if want != self._goto_anim:
            self._goto_anim = want
            self._play_animation(want)
        self.move(nx, ny)
        self._notify_chat_follow()

    def _play_animation(self, name: str):
        if name in ANIMATION_STATES and name in self._anim_frames:
            self._animator.play(ANIMATION_STATES[name], self._anim_frames[name])

    def _on_frame_changed(self, pixmap: QPixmap):
        self._current_pixmap = pixmap
        self.update()

    def _on_animation_finished(self, name: str):
        # When a one-shot animation ends, drive the appropriate follow-up.
        if name == "eat":
            self._state = PetState.IDLE
            self._play_animation("idle")
        elif name in ("idle_turn", "idle_look"):
            # A special idle just finished; return to the base loop.
            self._play_animation("idle")
        elif name == "disappear" and self._teleport_pending is not None:
            # Snap to the target and start the appear animation.
            tx, ty, _cb = self._teleport_pending
            self.move(tx, ty)
            self._notify_chat_follow()
            self._play_animation("appear")
        elif name == "appear" and self._teleport_pending is not None:
            _tx, _ty, cb = self._teleport_pending
            self._teleport_pending = None
            self._state = PetState.IDLE
            self._play_animation("idle")
            if cb:
                cb()

    def _maybe_special_idle(self):
        """Every 30s: if plain-idle and free, 50% chance to play a special idle."""
        if self._state != PetState.IDLE:
            return
        # Suppress while an errand / teleport is in-flight.
        if self._goto_timer.isActive() or self._teleport_pending is not None:
            return
        # Only fire when the currently playing animation is the base idle loop
        # — don't interrupt an ongoing special idle or one-shot.
        if self._animator.current_animation_name != "idle":
            return
        if random.random() >= 0.5:
            return
        candidates = [n for n in ("idle_turn", "idle_look") if n in self._anim_frames]
        if not candidates:
            return
        self._play_animation(random.choice(candidates))

    def _feed(self):
        """Trigger the eating animation."""
        if "eat" not in self._anim_frames:
            return
        self._state = PetState.EATING
        self._walk_timer.stop()
        self._play_animation("eat")

    def paintEvent(self, event):
        if not self._current_pixmap:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        display_size = QSize(FRAME_WIDTH * self._scale, FRAME_HEIGHT * self._scale)
        scaled = self._current_pixmap.scaled(
            display_size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        painter.drawPixmap(0, 0, scaled)
        painter.end()

    # --- Mouse interaction ---

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._drag_offset = event.pos()

    def mouseMoveEvent(self, event):
        if self._dragging:
            self.move(self.pos() + event.pos() - self._drag_offset)
            self._notify_chat_follow()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._open_chat()

    def _open_chat(self):
        self._chat.show_near(self.x(), self.y(), self.width())

    def _forage_now(self):
        if hasattr(self, "_feeding"):
            self._feeding.forage_now()

    def _open_settings(self):
        from .ui.settings_dialog import SettingsDialog
        dialog = SettingsDialog(self)
        dialog.settings_saved.connect(self._apply_settings)
        dialog.exec()

    def _apply_settings(self):
        """Re-read pet config and apply changes live."""
        from .utils.config import reload_config
        reload_config()
        self._config = get_pet_config()
        self._walk_speed = self._config.get("walk_speed", 2)

        new_scale = self._config.get("sprite_scale", 1)
        if new_scale != self._scale:
            self._scale = new_scale
            self.setFixedSize(FRAME_WIDTH * self._scale, FRAME_HEIGHT * self._scale)
            self.update()

        # Toggle wandering live
        self._wander = self._config.get("wander", True)
        if self._wander:
            if not self._state_timer.isActive():
                self._schedule_next_switch()
        else:
            self._state_timer.stop()
            self._walk_timer.stop()
            if self._state == PetState.WALKING:
                self._state = PetState.IDLE
                self._play_animation("idle")

        # Refresh the chat bubble so it picks up the new name / system prompt
        if hasattr(self, "_chat"):
            self._chat.reload_config()
        if hasattr(self, "_feeding"):
            self._feeding.reload_config()

    def _on_chat_response(self, parsed):
        """React to the pet's reply: trigger the matching animation."""
        action = getattr(parsed, "action", "idle")
        if action == "eat":
            self._feed()
        elif action == "wave":
            # No dedicated wave sprite yet; fall back to a brief idle emphasis
            self._play_animation("idle")
        elif action == "jump":
            self._play_animation("idle")
        # Chat replies can nudge affection (parser clamps to ±5)
        affection = getattr(parsed, "affection", 0)
        if affection and hasattr(self, "_stats"):
            self._stats.add_affection(affection)

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        state_action = menu.addAction(f"状态: {self._state.value}")
        state_action.setEnabled(False)
        menu.addSeparator()

        chat_action = menu.addAction("聊天 💬")
        chat_action.triggered.connect(self._open_chat)

        feed_action = menu.addAction("喂食 🍪")
        feed_action.triggered.connect(self._feed)

        forage_action = menu.addAction("觅食 🔍")
        forage_action.triggered.connect(self._forage_now)

        settings_action = menu.addAction("设置 ⚙️")
        settings_action.triggered.connect(self._open_settings)

        anim_menu = menu.addMenu("测试动画")
        for name in ANIMATION_STATES:
            action = anim_menu.addAction(name)
            action.triggered.connect(lambda checked, n=name: self._play_animation(n))

        menu.addSeparator()
        quit_action = menu.addAction("退出")
        quit_action.triggered.connect(self._quit)
        menu.exec(event.globalPos())

    def _quit(self):
        from PyQt6.QtWidgets import QApplication
        if hasattr(self, "_feeding"):
            self._feeding.stop()
        if hasattr(self, "_panel"):
            self._panel.close()
        if hasattr(self, "_chat"):
            self._chat.close()
        QApplication.quit()
