import sys
import json
from pathlib import Path


def get_project_root() -> Path:
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS)
    return Path(__file__).parent.parent.parent


def get_user_config_dir() -> Path:
    """Writable directory for user settings.

    When frozen (packaged .exe) the project root is a read-only temp dir, so we
    persist user settings under %APPDATA%/LLMPet. In development we keep them in
    the project's config/ folder for convenience.
    """
    if getattr(sys, 'frozen', False):
        import os
        base = os.environ.get("APPDATA") or str(Path.home())
        d = Path(base) / "LLMPet"
    else:
        d = get_project_root() / "config"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_writable_config_path() -> Path:
    """Path where user-edited settings.json is saved."""
    return get_user_config_dir() / "settings.json"


def get_config_path() -> Path:
    """Path to load config from, preferring user settings over the template."""
    user_settings = get_writable_config_path()
    if user_settings.exists():
        return user_settings
    root = get_project_root()
    settings = root / "config" / "settings.json"
    if settings.exists():
        return settings
    return root / "config" / "settings.example.json"


def get_example_config_path() -> Path:
    return get_project_root() / "config" / "settings.example.json"


def get_assets_path() -> Path:
    return get_project_root() / "assets"


def get_data_path() -> Path:
    root = get_project_root()
    data = root / "data"
    data.mkdir(exist_ok=True)
    return data


def get_trash_path() -> Path:
    """Project-local recycle bin for files the pet has eaten.

    Per demo spec, eaten files go here rather than the system recycle bin so
    the user can recover them without leaving the project.
    """
    trash = get_data_path() / "trash"
    trash.mkdir(exist_ok=True)
    return trash
