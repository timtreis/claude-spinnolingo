"""Glue between config, packs, scheduler and the settings writer."""

from __future__ import annotations

from typing import List, Optional, Tuple

from . import config, fsutil, packs, paths, scheduler, settings_io


def load_state() -> dict:
    state = fsutil.read_json(paths.state_path(), {})
    return state if isinstance(state, dict) else {}


def rotate_now(event: str, cfg: Optional[dict] = None) -> Tuple[str, List[str]]:
    """Pick new words and write them to settings.json. Returns (status, words).

    The whole read-rotate-save sequence holds a lock, so two Claude Code
    sessions rotating at the same moment cannot overwrite each other's progress.
    """
    with fsutil.locked(paths.lock_path()) as ok:
        if not ok:
            return "skip: another session is rotating", []
        return _rotate(event, cfg)


def _rotate(event: str, cfg: Optional[dict]) -> Tuple[str, List[str]]:
    cfg = cfg or config.load()
    if not cfg["enabled"]:
        return "skip: not enabled (run /spinnolingo:setup)", []
    if event == "prompt" and cfg["rotate_on"] != "prompt":
        return "skip: rotating per session", []
    pack = packs.load(cfg["pack"])
    if pack is None or not pack.entries:
        return "skip: pack %r not found or empty" % cfg["pack"], []
    state = load_state()
    pstate = state.setdefault("packs", {}).setdefault(pack.id, {})
    words = scheduler.rotate(pack.entries, pstate, cfg)
    if not words:
        return "skip: nothing to show (daily new-word cap is 0 and nothing to review)", []
    status = settings_io.write_verbs(words, cfg["mode"], ours=state.get("last_written"))
    if status.startswith("ok"):
        # Only record progress if the words actually reached the spinner.
        state["last_written"] = words
        fsutil.write_json(paths.state_path(), state)
    return status, words
