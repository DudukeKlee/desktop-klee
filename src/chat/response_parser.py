"""Parse LLM responses with trailing metadata.

Expected format:
    <dialogue text>
    ---
    [emotion:happy]
    [action:wave]
    [affection:+2]

The metadata block is optional; if absent, the whole text is treated as
dialogue with default metadata.
"""
from __future__ import annotations
import re
from dataclasses import dataclass


VALID_EMOTIONS = {"happy", "excited", "sad", "surprised", "normal"}
VALID_ACTIONS = {"idle", "wave", "eat", "jump"}


@dataclass
class ParsedResponse:
    text: str
    emotion: str = "normal"
    action: str = "idle"
    affection: int = 0


def _parse_metadata(block: str) -> dict:
    meta = {}
    for key, raw in re.findall(r"\[(\w+)\s*:\s*([^\]]*)\]", block):
        meta[key.lower()] = raw.strip()
    return meta


def parse_response(raw: str) -> ParsedResponse:
    """Split a full LLM response into dialogue + metadata."""
    raw = (raw or "").strip()
    if not raw:
        return ParsedResponse(text="")

    # Split on a line that is just dashes (--- or more)
    parts = re.split(r"\n\s*-{3,}\s*\n", raw, maxsplit=1)
    dialogue = parts[0].strip()
    meta = _parse_metadata(parts[1]) if len(parts) > 1 else {}

    emotion = meta.get("emotion", "normal").lower()
    if emotion not in VALID_EMOTIONS:
        emotion = "normal"

    action = meta.get("action", "idle").lower()
    if action not in VALID_ACTIONS:
        action = "idle"

    affection = 0
    raw_aff = meta.get("affection", "0")
    m = re.search(r"-?\d+", raw_aff)
    if m:
        affection = max(-5, min(5, int(m.group())))

    return ParsedResponse(
        text=dialogue,
        emotion=emotion,
        action=action,
        affection=affection,
    )


def strip_metadata_for_streaming(accumulated: str) -> str:
    """During streaming, show only the dialogue portion (before the --- marker)."""
    marker = re.search(r"\n\s*-{3,}", accumulated)
    if marker:
        return accumulated[: marker.start()].strip()
    return accumulated
