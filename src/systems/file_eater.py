"""File eater: find and safely remove edible files from the desktop.

Edible = a .txt file under MAX_SIZE bytes whose name contains the keyword
(default "食物"). Deletion goes to a project-local "trash" folder under
`data/trash/` (demo spec) so the user can recover eaten files without
leaving the project.
"""
from __future__ import annotations
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

from ..utils.paths import get_trash_path

MAX_SIZE = 2048  # 2 KB
KEYWORD = "食物"
EXTENSIONS = (".txt",)


@dataclass
class FoodFile:
    path: Path
    content: str       # decoded text (empty string if the file is empty)
    is_empty: bool


def default_scan_dirs() -> list[Path]:
    """Desktop locations, accounting for the common OneDrive redirect."""
    home = Path.home()
    candidates = [home / "Desktop", home / "OneDrive" / "Desktop"]
    return [d for d in candidates if d.is_dir()]


def _resolve_dirs(scan_paths: list[str]) -> list[Path]:
    if not scan_paths:
        return default_scan_dirs()
    return [Path(p) for p in scan_paths if Path(p).is_dir()]


def is_edible(path: Path) -> bool:
    if not path.is_file():
        return False
    if path.suffix.lower() not in EXTENSIONS:
        return False
    if KEYWORD not in path.name:
        return False
    try:
        return path.stat().st_size < MAX_SIZE
    except OSError:
        return False


def scan(scan_paths: list[str] | None = None) -> list[Path]:
    """Return all edible file paths across the configured directories."""
    found: list[Path] = []
    for d in _resolve_dirs(scan_paths or []):
        try:
            for entry in d.iterdir():
                if is_edible(entry):
                    found.append(entry)
        except OSError:
            continue
    return found


def read_food(path: Path) -> FoodFile:
    """Read an edible file's content. Decoding failures fall back to empty."""
    try:
        raw = path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        raw = ""
    return FoodFile(path=path, content=raw, is_empty=(len(raw) == 0))


def consume(path: Path) -> bool:
    """Move the eaten file to the project-local trash folder.

    On name collision, append a compact timestamp before the suffix so nothing
    is silently overwritten. Falls back to False on any I/O error (the caller
    keeps the pet fed but leaves the file alone).
    """
    try:
        trash = get_trash_path()
        target = trash / path.name
        if target.exists():
            ts = time.strftime("%Y%m%d-%H%M%S")
            target = trash / f"{path.stem}.{ts}{path.suffix}"
        shutil.move(str(path), str(target))
        return True
    except OSError:
        return False
