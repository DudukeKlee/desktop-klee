"""Chat controller: wires the input window, speech bubble, and LLM worker.

The pet's replies appear in a SpeechBubble that follows the pet. The player
types in a separate draggable, closable ChatInput window. Conversation history
is kept in-memory for context.
"""
from __future__ import annotations

from PyQt6.QtCore import QObject, pyqtSignal

from .llm_client import LLMWorker, build_messages
from .response_parser import parse_response, strip_metadata_for_streaming
from .speech_bubble import SpeechBubble
from .chat_input import ChatInput
from ..utils.config import get_ai_config, get_pet_config

MAX_HISTORY_MESSAGES = 20  # demo spec: 20 messages of chat context total


class ChatController(QObject):
    """Owns the chat UI windows and LLM streaming. Emits response_ready."""

    response_ready = pyqtSignal(object)  # ParsedResponse

    def __init__(self, stats=None, parent=None):
        super().__init__(parent)
        self._history: list[dict] = []
        self._worker: LLMWorker | None = None
        self._streaming_text = ""
        self._pending_user = ""
        self._stats = stats  # PetStats, for affection-tier prompt selection

        self._pet_name = get_pet_config().get("name", "宠物")

        self._bubble = SpeechBubble()
        self._bubble.set_name(self._pet_name)

        self._input = ChatInput()
        self._input.set_title(self._pet_name)
        self._input.send_message.connect(self._on_user_send)

    def attach_stats(self, stats):
        """Late-bind PetStats so the controller can pick affection-tier prompts."""
        self._stats = stats

    # --- Public API used by PetWindow ---

    def show_near(self, pet_x: int, pet_y: int, pet_w: int):
        """Open the input window near the pet and point the bubble at the pet."""
        self._bubble.follow(pet_x, pet_y, pet_w)
        # Place input below the pet
        self._input.show_at(pet_x + pet_w // 2 - self._input.width() // 2,
                            pet_y + 220)

    def follow(self, pet_x: int, pet_y: int, pet_w: int):
        """Keep the speech bubble anchored to the pet as it moves."""
        self._bubble.follow(pet_x, pet_y, pet_w)

    def say(self, text: str):
        """Show a one-off line in the speech bubble (e.g. an eating comment)."""
        self._bubble.set_text(text)

    def hide_bubble(self):
        """Hide the speech bubble (used to clear transient eating comments)."""
        if not (self._worker and self._worker.isRunning()):
            self._bubble.hide()

    def reload_config(self):
        self._pet_name = get_pet_config().get("name", "宠物")
        self._bubble.set_name(self._pet_name)
        self._input.set_title(self._pet_name)

    def close(self):
        self._bubble.close()
        self._input.close()

    # --- Internal flow ---

    def _on_user_send(self, text: str):
        if self._worker and self._worker.isRunning():
            return
        self._input.set_busy(True)
        self._bubble.set_text("…")

        cfg = get_ai_config()
        # Pick the affection-tier prompt from the AI config (or the built-in
        # fallback) so the pet's tone tracks the relationship.
        from .prompts import select_prompt
        affection = self._stats.affection if self._stats is not None else 50
        system_prompt = select_prompt(cfg, affection)
        # Append the current affection as JSON to the user message, so the
        # model can factor the relationship into its reply.
        import json as _json
        augmented = f"{text}\n{_json.dumps({'affection': affection})}"
        messages = build_messages(system_prompt, self._history, augmented)
        self._pending_user = text  # store the user's original text in history
        self._streaming_text = ""

        self._worker = LLMWorker(messages, self)
        self._worker.chunk_received.connect(self._on_chunk)
        self._worker.finished_ok.connect(self._on_finished)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def _on_chunk(self, piece: str):
        self._streaming_text += piece
        visible = strip_metadata_for_streaming(self._streaming_text)
        self._bubble.set_text(visible)

    def _on_finished(self, full_text: str):
        parsed = parse_response(full_text)
        self._bubble.set_text(parsed.text or "…")

        self._history.append({"role": "user", "content": self._pending_user})
        self._history.append({"role": "assistant", "content": parsed.text})
        if len(self._history) > MAX_HISTORY_MESSAGES:
            self._history = self._history[-MAX_HISTORY_MESSAGES:]

        self._input.set_busy(False)
        self.response_ready.emit(parsed)

    def _on_failed(self, error: str):
        self._bubble.set_text(f"（{error}）")
        self._input.set_busy(False)


# Backwards-compatible alias
ChatBubble = ChatController
