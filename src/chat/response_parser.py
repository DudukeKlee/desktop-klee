"""Parse LLM responses with trailing metadata.

Expected format (demo spec):
    <dialogue text>
    ---+++---
    {"affection": 2}

The dialogue text goes to the user; the JSON after the separator drives the
affection stat. If the separator is missing, the entire text is treated as
dialogue with default metadata.
"""
from __future__ import annotations
import json
import re
from dataclasses import dataclass


SEPARATOR = "---+++---"
# Regex form tolerant of surrounding whitespace / a leading newline.
_SEPARATOR_RE = re.compile(r"\n\s*-{3,}\+{3,}-{3,}\s*")

# Legacy metadata tags: still parsed if the model emits them (so old training
# runs keep working) but the demo spec is JSON-only.
VALID_EMOTIONS = {"happy", "excited", "sad", "surprised", "normal"}
VALID_ACTIONS = {"idle", "wave", "eat", "jump"}


@dataclass
class ParsedResponse:
    text: str
    emotion: str = "normal"
    action: str = "idle"
    affection: int = 0


def _parse_legacy_tags(block: str) -> dict:
    meta = {}
    for key, raw in re.findall(r"\[(\w+)\s*:\s*([^\]]*)\]", block):
        meta[key.lower()] = raw.strip()
    return meta


def _parse_affection_json(block: str) -> tuple[int, dict]:
    """Return (affection, legacy_meta). Try JSON first, fall back to tags."""
    m = re.search(r"\{.*\}", block, re.DOTALL)
    if m:
        try:
            data = json.loads(m.group())
            aff = int(data.get("affection", 0))
            return aff, {}
        except (json.JSONDecodeError, TypeError, ValueError):
            pass
    tags = _parse_legacy_tags(block)
    raw_aff = tags.get("affection", "0")
    mnum = re.search(r"-?\d+", raw_aff)
    return (int(mnum.group()) if mnum else 0), tags


def parse_response(raw: str) -> ParsedResponse:
    """Split a full LLM response into dialogue + metadata."""
    raw = (raw or "").strip()
    if not raw:
        return ParsedResponse(text="")

    parts = _SEPARATOR_RE.split(raw, maxsplit=1)
    dialogue = parts[0].strip()
    tail = parts[1] if len(parts) > 1 else ""

    affection, tags = _parse_affection_json(tail)
    # Demo spec caps chat-driven affection at ±2 per turn.
    affection = max(-2, min(2, affection))

    emotion = tags.get("emotion", "normal").lower()
    if emotion not in VALID_EMOTIONS:
        emotion = "normal"

    action = tags.get("action", "idle").lower()
    if action not in VALID_ACTIONS:
        action = "idle"

    return ParsedResponse(
        text=dialogue,
        emotion=emotion,
        action=action,
        affection=affection,
    )


def strip_metadata_for_streaming(accumulated: str) -> str:
    """During streaming, show only the dialogue portion (before the separator)."""
    marker = _SEPARATOR_RE.search(accumulated)
    if marker:
        return accumulated[: marker.start()].strip()
    return accumulated
