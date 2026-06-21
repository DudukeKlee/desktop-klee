from __future__ import annotations
import json
from .paths import get_config_path, get_writable_config_path, get_example_config_path

_config: dict | None = None


def _load_example() -> dict:
    try:
        with open(get_example_config_path(), "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def _deep_merge(base: dict, override: dict) -> dict:
    """Merge override into base recursively, returning a new dict."""
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config() -> dict:
    global _config
    if _config is None:
        # Start from the example template so every key has a default,
        # then overlay the user's saved settings.
        defaults = _load_example()
        try:
            with open(get_config_path(), "r", encoding="utf-8") as f:
                user = json.load(f)
        except (OSError, json.JSONDecodeError):
            user = {}
        _config = _deep_merge(defaults, user)
    return _config


def save_config(new_config: dict) -> None:
    """Persist config to the writable location and refresh the in-memory copy."""
    global _config
    path = get_writable_config_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(new_config, f, ensure_ascii=False, indent=2)
    _config = new_config


def reload_config() -> dict:
    """Force a re-read from disk on next access."""
    global _config
    _config = None
    return load_config()


def get_pet_config() -> dict:
    return load_config().get("pet", {})


def get_ai_config() -> dict:
    return load_config().get("ai", {})
