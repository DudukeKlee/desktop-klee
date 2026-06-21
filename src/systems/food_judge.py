"""Food judge: ask the LLM to taste a file's content and rate it.

Runs on a background QThread (like LLMWorker) so the UI never blocks. The model
returns strict JSON: a hunger restore amount, an affection delta, and a short
in-character taste comment shown in the speech bubble.

Mapping the user's spec:
- positive (praise / 夸奖 / 赞美): hunger +20~40, affection +1~3
- neutral  (平淡):               hunger +10~20, affection  0
- negative (辱骂 / 难吃):         hunger +5~10,  affection -1~3
"""
from __future__ import annotations
import json
import re
from dataclasses import dataclass

from PyQt6.QtCore import QThread, pyqtSignal

from ..utils.config import get_ai_config

JUDGE_SYSTEM = (
    "你是一只桌面宠物，正在『吃』一个文本文件。请以宠物的口吻品尝文件内容，"
    "并严格只输出一个 JSON 对象，不要任何额外文字或代码块标记。字段：\n"
    '  "hunger": 整数，本次回复的饥饿值（吃饱程度）。积极/夸奖内容给 20~40，'
    "平淡内容给 10~20，消极/辱骂内容给 5~10。\n"
    '  "affection": 整数好感度变化。积极 +1~+3，平淡 0，消极 -1~-3。\n'
    '  "comment": 一句简短的点评味道的话，如「好好吃！」「一般般」「难吃！」，'
    "带宠物口吻，不超过 15 字。\n"
    "判定依据：内容是否在夸奖、赞美这只宠物，越积极给得越高。"
)


@dataclass
class Judgement:
    hunger: int
    affection: int
    comment: str


def _clamp(v, lo, hi):
    return int(max(lo, min(hi, v)))


def parse_judgement(raw: str) -> Judgement:
    """Extract the JSON object from the model output and clamp to spec ranges."""
    fallback = Judgement(hunger=15, affection=0, comment="唔…")
    m = re.search(r"\{.*\}", raw or "", re.DOTALL)
    if not m:
        return fallback
    try:
        data = json.loads(m.group())
    except json.JSONDecodeError:
        return fallback
    return Judgement(
        hunger=_clamp(data.get("hunger", 15), 5, 40),
        affection=_clamp(data.get("affection", 0), -3, 3),
        comment=str(data.get("comment", "")).strip()[:30] or "唔…",
    )


class FoodJudgeWorker(QThread):
    """Judges one file's content. Emits a Judgement on success."""

    judged = pyqtSignal(object)   # Judgement
    failed = pyqtSignal(str)

    def __init__(self, filename: str, content: str, parent=None):
        super().__init__(parent)
        self._filename = filename
        self._content = content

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

        user_msg = f"文件名：{self._filename}\n文件内容：\n{self._content[:1500]}"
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
