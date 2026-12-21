"""User configuration stored in ~/.claude/spinnolingo/config.json."""

from __future__ import annotations

from typing import Any, Dict

from . import fsutil, paths

DEFAULTS: Dict[str, Any] = {
    "enabled": False,               # set by /spinnolingo:setup, cleared by /spinnolingo:disable
    "pack": "en-es",
    "rotate_on": "prompt",          # "prompt" (every message) or "session" (session start only)
    "words_per_rotation": 20,
    "new_per_day": 20,              # cap on words introduced per calendar day
    "translation_probability": 0.5, # chance a word is shown with its translation
    "mode": "replace",              # spinnerVerbs mode: "replace" or "append"
}

_LIMITS = {
    "words_per_rotation": (1, 200),
    "new_per_day": (0, 1000),
    "translation_probability": (0.0, 1.0),
}
_CHOICES = {"rotate_on": ("prompt", "session"), "mode": ("replace", "append")}


def coerce(key: str, value: Any) -> Any:
    """Validate one setting; raise ValueError with a readable message."""
    if key not in DEFAULTS:
        raise ValueError("unknown setting %r" % key)
    if key in _CHOICES:
        if value not in _CHOICES[key]:
            raise ValueError("%s must be one of %s" % (key, ", ".join(_CHOICES[key])))
        return value
    if key in ("enabled",):
        if isinstance(value, str):
            value = value.lower() in ("1", "true", "yes", "on")
        return bool(value)
    if key == "pack":
        return str(value)
    lo, hi = _LIMITS[key]
    num = float(value) if key == "translation_probability" else int(value)
    if not lo <= num <= hi:
        raise ValueError("%s must be between %s and %s" % (key, lo, hi))
    return num


def load() -> Dict[str, Any]:
    cfg = dict(DEFAULTS)
    data = fsutil.read_json(paths.config_path(), {})
    if isinstance(data, dict):
        for k, v in data.items():
            try:
                cfg[k] = coerce(k, v)
            except (ValueError, TypeError):
                pass
    return cfg


def save(cfg: Dict[str, Any]) -> None:
    fsutil.write_json(paths.config_path(), {k: cfg[k] for k in DEFAULTS})
