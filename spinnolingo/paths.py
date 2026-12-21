"""Filesystem locations, all overridable through environment variables.

SPINNOLINGO_SETTINGS_PATH  settings.json the writer edits (use a sandbox file in development)
SPINNOLINGO_HOME           folder for config.json, state.json, backup.json and user packs
CLAUDE_CONFIG_DIR          Claude Code's own config folder override, respected as a fallback
"""

from __future__ import annotations

import os
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent


def claude_dir() -> Path:
    env = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(env).expanduser() if env else Path.home() / ".claude"


def settings_path() -> Path:
    env = os.environ.get("SPINNOLINGO_SETTINGS_PATH")
    return Path(env).expanduser() if env else claude_dir() / "settings.json"


def home() -> Path:
    env = os.environ.get("SPINNOLINGO_HOME")
    return Path(env).expanduser() if env else claude_dir() / "spinnolingo"


def config_path() -> Path:
    return home() / "config.json"


def state_path() -> Path:
    return home() / "state.json"


def backup_path() -> Path:
    return home() / "backup.json"


def lock_path() -> Path:
    return home() / ".lock"


def log_path() -> Path:
    return home() / "spinnolingo.log"


def builtin_decks_dir() -> Path:
    return PLUGIN_ROOT / "decks"


def user_decks_dir() -> Path:
    return home() / "decks"
