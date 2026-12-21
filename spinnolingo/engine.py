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

    event is "turn" (Stop hook: Claude finished answering), "session"
    (SessionStart) or a CLI command such as "setup". Measured with Claude
    Code 2.1.353: a settings change is applied when the next message is
    sent, after that turn's spinner word has been picked, whatever the
    delay. So a word written when turn k ends is shown on turn k+2, exactly
    once. Writing on UserPromptSubmit instead raced with that reload and
    produced repeats and skips.
    At session start, a word that is already waiting is kept, so it is not
    skipped without being shown.

    The whole read-pick-save sequence holds a lock, so two Claude Code
    sessions at the same moment cannot overwrite each other's progress.
    """
    with fsutil.locked(paths.lock_path()) as ok:
        if not ok:
            return "skip: another session is rotating", []
        return _rotate(event, cfg)


def _current_verbs() -> Optional[list]:
    try:
        raw = settings_io.get_raw(paths.settings_path().read_text(encoding="utf-8"))
        return json.loads(raw).get("verbs") if raw else None
    except (OSError, ValueError, AttributeError, settings_io.SettingsError):
        return None


def _rotate(event: str, cfg: Optional[dict]) -> Tuple[str, List[str]]:
    cfg = cfg or config.load()
    if not cfg["enabled"]:
        return "skip: not enabled (run /spinnolingo:setup)", []
    pack = packs.load(cfg["pack"])
    if pack is None or not pack.entries:
        return "skip: pack %r not found or empty" % cfg["pack"], []
    state = load_state()
    last = state.get("last_written")
    if event == "session" and last and _current_verbs() == last:
        return "skip: word still waiting to be shown", []
    pstate = state.setdefault("packs", {}).setdefault(pack.id, {})
    word = scheduler.next_word(pack.entries, pstate, cfg)
    if not word:
        return "skip: nothing to show (daily new-word limit reached and nothing to review)", []
    status = settings_io.write_verbs([word], "replace", ours=last)
    if status.startswith("ok"):
        # Only record progress if the word actually reached the spinner.
        state["last_written"] = [word]
        fsutil.write_json(paths.state_path(), state)
    return status, [word]
