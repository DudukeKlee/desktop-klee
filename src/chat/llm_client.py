"""OpenAI-compatible streaming LLM client running on a background QThread.

Emits chunks as they arrive so the UI can render a typewriter effect, then
emits the full text on completion for metadata parsing.
"""
from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal

from ..utils.config import get_ai_config


class LLMWorker(QThread):
    """Streams a single chat completion on a background thread."""

    chunk_received = pyqtSignal(str)   # incremental text delta
    finished_ok = pyqtSignal(str)      # full accumulated text
    failed = pyqtSignal(str)           # error message

    def __init__(self, messages: list[dict], parent=None):
        super().__init__(parent)
        self._messages = messages

    def run(self):
        try:
            from openai import OpenAI
        except ImportError:
            self.failed.emit("未安装 openai 库，请运行 pip install openai")
            return

        cfg = get_ai_config()
        api_key = cfg.get("api_key", "").strip()
        if not api_key or api_key == "sk-your-key-here":
            self.failed.emit("请先在 config/settings.json 配置 ai.api_key")
            return

        try:
            client = OpenAI(
                api_key=api_key,
                base_url=cfg.get("base_url", "https://api.openai.com/v1"),
            )
            stream = client.chat.completions.create(
                model=cfg.get("model", "gpt-4o-mini"),
                messages=self._messages,
                stream=True,
                temperature=0.9,
            )
            accumulated = ""
            for event in stream:
                if not event.choices:
                    continue
                delta = event.choices[0].delta
                piece = getattr(delta, "content", None)
                if piece:
                    accumulated += piece
                    self.chunk_received.emit(piece)
            self.finished_ok.emit(accumulated)
        except Exception as e:  # noqa: BLE001 - surface any API/network error to UI
            self.failed.emit(f"请求失败: {e}")


def build_messages(system_prompt: str, history: list[dict], user_input: str) -> list[dict]:
    """Assemble the message list for a completion."""
    messages: list[dict] = []
    if system_prompt.strip():
        messages.append({"role": "system", "content": system_prompt})
    messages.extend(history)
    messages.append({"role": "user", "content": user_input})
    return messages
