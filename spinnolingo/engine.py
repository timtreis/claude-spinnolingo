"""Glue between config, packs, scheduler and the settings writer."""

from __future__ import annotations

import json
from typing import List, Optional, Tuple

from . import config, fsutil, packs, paths, scheduler, settings_io


def load_state() -> dict:
    state = fsutil.read_json(paths.state_path(), {})
    return state if isinstance(state, dict) else {}


def rotate_now(event: str, cfg: Optional[dict] = None) -> Tuple[str, List[str]]:
    """Write the next word to settings.json. Returns (status, [word]).

    event is "turn" (Stop hook), "session" (SessionStart) or a CLI command
    such as "setup". Claude Code applies a settings change when the next
    message is sent, after that turn's spinner word has been picked, so a
    word written when a turn ends is shown on the turn after next. At session
    start a word that has not been shown yet is kept.

    The read-pick-save sequence holds a lock, so two sessions cannot
    overwrite each other's progress.
    """
    with fsutil.locked(paths.lock_path()) as ok:
        if not ok:
            return "skip: another session is rotating", []
        return _rotate(event, cfg)


EXTERNAL = "skip: spinnerVerbs changed outside spinnolingo; left as is (run /spinnolingo:setup to resume)"
_UNREADABLE = object()


def _current_verbs():
    """The verbs list in settings.json, None if the key is absent, _UNREADABLE on errors."""
    try:
        raw = settings_io.get_raw(paths.settings_path().read_text(encoding="utf-8"))
        return json.loads(raw).get("verbs") if raw else None
    except (OSError, ValueError, AttributeError, settings_io.SettingsError):
        return _UNREADABLE


def disable() -> str:
    """Turn spinnolingo off and restore the original spinner, under the lock."""
    with fsutil.locked(paths.lock_path(), timeout=10) as ok:
        if not ok:
            return "error: another session kept the lock; try again"
        cfg = config.load()
        cfg["enabled"] = False
        config.save(cfg)
        return settings_io.restore(ours=load_state().get("last_written"))


def _display(entry: packs.Entry, pack: packs.Pack, pstate: dict, mode: str) -> str:
    """The spinner text for entry: one of its sentences in sentence mode, else the word."""
    options = packs.sentences_for(pack, entry.word) if mode == "sentence" else []
    if not options:
        return scheduler.fmt(entry)
    s = options[pstate["cards"][entry.key][2] % len(options)]  # rotate through them
    return "%s (%s)" % (s.text, s.translation)


def _rotate(event: str, cfg: Optional[dict]) -> Tuple[str, List[str]]:
    cfg = cfg or config.load()
    if not cfg["enabled"]:
        return "skip: not enabled (run /spinnolingo:setup)", []
    pack = packs.load(cfg["pack"])
    if pack is None or not pack.entries:
        return "skip: pack %r not found or empty" % cfg["pack"], []
    state = load_state()
    last = state.get("last_written")
    current = _current_verbs()
    if last and current is not _UNREADABLE and current != last:
        if event in ("turn", "session"):
            # Someone else set or removed spinnerVerbs: never overwrite that.
            return EXTERNAL, []
        # An explicit setup or switch takes over: back up the newer value.
        settings_io.forget_backup()
    elif event == "session" and last and current == last:
        return "skip: word still waiting to be shown", []
    pstate = state.setdefault("packs", {}).setdefault(pack.id, {})
    entry = scheduler.next_entry(pack.entries, pstate, cfg)
    word = _display(entry, pack, pstate, cfg["mode"]) if entry else None
    if not word:
        return "skip: nothing to show (daily new-word limit reached and nothing to review)", []
    status = settings_io.write_verbs([word], ours=last)
    if status.startswith("ok"):
        # Only record progress if the word actually reached the spinner.
        state["last_written"] = [word]
        fsutil.write_json(paths.state_path(), state)
    return status, [word]
