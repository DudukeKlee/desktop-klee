"""Food judge: ask the LLM to taste a file's content and rate it.

Runs on a background QThread (like LLMWorker) so the UI never blocks. The
model returns strict JSON with three fields:

- `hunger`   : bonus on top of the base 20-hunger meal, in [-10, +5].
- `affection`: relationship shift for this meal, in [-2, +2].
- `comment`  : one short in-character taste line (<= 15 chars).

Demo spec: only the first non-empty file in a forage cycle gets judged. Empty
files never reach this worker at all.
"""
from __future__ import annotations
import json
import re
from dataclasses import dataclass

from PyQt6.QtCore import QThread, pyqtSignal

from ..utils.config import get_ai_config

# The pet reads only the first N characters of the file — anything beyond is
# ignored per spec (keeps prompt bounded, prevents huge attacks).
MAX_CONTENT_CHARS = 40

JUDGE_SYSTEM = (
    "你是一只桌面宠物，正在品尝一个食物文本。请以宠物的口吻品尝内容，"
    "并只输出一个 JSON 对象，不要任何额外文字或代码块标记。字段：\n"
    '  "hunger": 整数，本次内容在【基础 20 饱食度之上】的额外加成或惩罚。'
    "范围 [-10, +5]。夸奖 / 味道诱人 +1~+5；平淡 0；辱骂 / 难吃 -1~-10。\n"
    '  "affection": 整数好感度变化，范围 [-2, +2]。夸奖 +1~+2，平淡 0，辱骂 -1~-2。\n'
    '  "comment": 一句 15 字以内的味道点评，例如「好好吃！」「一般般」「难吃！」。'
)


@dataclass
class Judgement:
    hunger: int      # delta on top of the base 20-hunger meal
    affection: int
    comment: str


def _clamp(v, lo, hi):
    return int(max(lo, min(hi, v)))


def parse_judgement(raw: str) -> Judgement:
    """Extract the JSON object from the model output and clamp to spec ranges."""
    fallback = Judgement(hunger=0, affection=0, comment="唔…")
    m = re.search(r"\{.*\}", raw or "", re.DOTALL)
    if not m:
        return fallback
    try:
        data = json.loads(m.group())
    except json.JSONDecodeError:
        return fallback
    return Judgement(
        hunger=_clamp(data.get("hunger", 0), -10, 5),
        affection=_clamp(data.get("affection", 0), -2, 2),
        comment=str(data.get("comment", "")).strip()[:30] or "唔…",
    )


class FoodJudgeWorker(QThread):
    """Judges one file's content. Emits a Judgement on success."""

    judged = pyqtSignal(object)   # Judgement
    failed = pyqtSignal(str)

    def __init__(self, filename: str, content: str, parent=None):
        super().__init__(parent)
        self._filename = filename
        # Truncate to the demo spec's 40-character budget. Everything past
        # that is silently ignored.
        self._content = (content or "")[:MAX_CONTENT_CHARS]

    def run(self):
        try:
            from openai import OpenAI
        except ImportError:
            self.failed.emit("未安装 openai 库")
            return

        cfg = get_ai_config()
        api_key = cfg.get("api_key", "").strip()
        if not api_key or api_key == "sk-your-key-here":
            self.failed.emit("未配置 api_key")
            return

        user_msg = f"文件名：{self._filename}\n文件内容（最多 {MAX_CONTENT_CHARS} 字）：\n{self._content}"
        try:
            client = OpenAI(api_key=api_key,
                            base_url=cfg.get("base_url", "https://api.openai.com/v1"))
            resp = client.chat.completions.create(
                model=cfg.get("model", "gpt-4o-mini"),
                messages=[{"role": "system", "content": JUDGE_SYSTEM},
                          {"role": "user", "content": user_msg}],
                temperature=0.7,
            )
            text = resp.choices[0].message.content or ""
            self.judged.emit(parse_judgement(text))
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))
