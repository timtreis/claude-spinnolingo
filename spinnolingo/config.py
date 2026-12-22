"""User configuration stored in ~/.claude/spinnolingo/config.json."""

from __future__ import annotations

from typing import Any, Dict

from . import fsutil, paths

DEFAULTS: Dict[str, Any] = {
    "enabled": False,    # set by /spinnolingo:setup, cleared by /spinnolingo:disable
    "pack": "en-es",
    "start_rank": 1,     # words ranked below this are treated as known and never shown
    "new_per_day": 20,   # cap on words introduced per calendar day
    "mode": "word",      # "word" or "sentence": what the spinner shows
}

MODES = ("word", "sentence")

# Starting levels offered by setup: frequency rank to start from.
LEVELS = {"beginner": 1, "intermediate": 500, "advanced": 1500}

_LIMITS = {"start_rank": (1, 100000), "new_per_day": (0, 1000)}


def coerce(key: str, value: Any) -> Any:
    """Validate one setting; raise ValueError with a readable message."""
    if key not in DEFAULTS:
        raise ValueError("unknown setting %r" % key)
    if key == "enabled":
        if isinstance(value, str):
            value = value.lower() in ("1", "true", "yes", "on")
        return bool(value)
    if key == "pack":
        return str(value)
    if key == "mode":
        if value not in MODES:
            raise ValueError("mode must be one of %s" % ", ".join(MODES))
        return value
    lo, hi = _LIMITS[key]
    num = int(value)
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
                pass  # unknown or invalid keys are ignored
    return cfg


def save(cfg: Dict[str, Any]) -> None:
    fsutil.write_json(paths.config_path(), {k: cfg[k] for k in DEFAULTS})
