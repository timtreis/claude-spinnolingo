"""Edit only the top-level "spinnerVerbs" key of Claude Code's settings.json.

The file is never re-serialized: the byte span of the spinnerVerbs
value is found with the stdlib JSON decoder and text is spliced in or out, so
every other byte of the user's file is preserved. After each edit the result is parsed
again and compared with the original: anything other than spinnerVerbs
changing aborts the write.

All public functions return a short status string and never raise on bad
input files; callers log the status.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, List, NamedTuple, Optional

from . import fsutil, paths

KEY = "spinnerVerbs"
_WS = " \t\n\r"
_decoder = json.JSONDecoder()


class SettingsError(Exception):
    pass


class Member(NamedTuple):
    key: str
    key_start: int
    value_start: int
    value_end: int


class Layout(NamedTuple):
    open_brace: int
    close_brace: int
    members: List[Member]


def _skip_ws(text: str, i: int) -> int:
    while i < len(text) and text[i] in _WS:
        i += 1
    return i


def scan(text: str) -> Layout:
    """Return the positions of every top-level member of a JSON object."""
    i = _skip_ws(text, 1 if text.startswith("\ufeff") else 0)
    if i >= len(text) or text[i] != "{":
        raise SettingsError("top level is not a JSON object")
    open_brace = i
    members: List[Member] = []
    i = _skip_ws(text, i + 1)
    if i < len(text) and text[i] == "}":
        close = i
    else:
        while True:
            if i >= len(text) or text[i] != '"':
                raise SettingsError("expected a key at offset %d" % i)
            key_start = i
            try:
                key, i = _decoder.raw_decode(text, i)
            except ValueError as e:
                raise SettingsError(str(e))
            i = _skip_ws(text, i)
            if i >= len(text) or text[i] != ":":
                raise SettingsError("expected ':' at offset %d" % i)
            i = _skip_ws(text, i + 1)
            try:
                _, end = _decoder.raw_decode(text, i)
            except ValueError as e:
                raise SettingsError(str(e))
            members.append(Member(key, key_start, i, end))
            i = _skip_ws(text, end)
            if i < len(text) and text[i] == ",":
                i = _skip_ws(text, i + 1)
                continue
            if i < len(text) and text[i] == "}":
                close = i
                break
            raise SettingsError("expected ',' or '}' at offset %d" % i)
    if _skip_ws(text, close + 1) != len(text):
        raise SettingsError("trailing content after the top-level object")
    if sum(m.key == KEY for m in members) > 1:
        raise SettingsError("duplicate %s keys" % KEY)
    return Layout(open_brace, close, members)


def _line_indent(text: str, pos: int) -> str:
    start = text.rfind("\n", 0, pos) + 1
    j = start
    while j < pos and text[j] in " \t":
        j += 1
    return text[start:j]


def _indent_unit(text: str, layout: Layout) -> str:
    for m in layout.members:
        ind = _line_indent(text, m.key_start)
        if ind:
            return ind
    return "  "


def _serialize(value: Any, base: str, unit: str) -> str:
    return json.dumps(value, ensure_ascii=False, indent=unit).replace("\n", "\n" + base)


def _find(layout: Layout) -> Optional[int]:
    for idx, m in enumerate(layout.members):
        if m.key == KEY:
            return idx
    return None


def _without_key(obj: dict) -> dict:
    return {k: v for k, v in obj.items() if k != KEY}


def get_raw(text: str) -> Optional[str]:
    """Exact source text of the spinnerVerbs value, or None if absent."""
    layout = scan(text)
    idx = _find(layout)
    if idx is None:
        return None
    m = layout.members[idx]
    return text[m.value_start:m.value_end]


def set_raw(text: str, raw_value: str) -> str:
    """Return text with spinnerVerbs set to raw_value (already JSON text)."""
    layout = scan(text)
    idx = _find(layout)
    if idx is not None:
        m = layout.members[idx]
        new = text[:m.value_start] + raw_value + text[m.value_end:]
    elif layout.members:
        last = layout.members[-1]
        base = _line_indent(text, last.key_start)
        if text.rfind("\n", 0, last.key_start) < layout.open_brace:
            # Members share the line with "{": stay on one line.
            new = text[:last.value_end] + ", " + json.dumps(KEY) + ": " + raw_value + text[last.value_end:]
        else:
            new = (text[:last.value_end] + ",\n" + base + json.dumps(KEY) + ": " + raw_value
                   + text[last.value_end:])
    else:
        ob, cb = layout.open_brace, layout.close_brace
        new = text[:ob + 1] + "\n  " + json.dumps(KEY) + ": " + raw_value + "\n" + text[cb:]
    _check(text, new, json.loads(raw_value))
    return new


def remove(text: str) -> str:
    """Return text without the spinnerVerbs key (unchanged if absent)."""
    layout = scan(text)
    idx = _find(layout)
    if idx is None:
        return text
    ms = layout.members
    m = ms[idx]
    if idx > 0:
        new = text[:ms[idx - 1].value_end] + text[m.value_end:]
    elif len(ms) > 1:
        new = text[:m.key_start] + text[ms[1].key_start:]
    else:
        new = text[:layout.open_brace + 1] + text[layout.close_brace:]
    _check(text, new, None, expect_absent=True)
    return new


def set_value(text: str, value: Any) -> str:
    """Return text with spinnerVerbs set to value, formatted like the file."""
    layout = scan(text)
    unit = _indent_unit(text, layout)
    idx = _find(layout)
    if idx is not None:
        base = _line_indent(text, layout.members[idx].key_start)
    elif layout.members:
        base = _line_indent(text, layout.members[-1].key_start)
    else:
        base = unit
    return set_raw(text, _serialize(value, base, unit))


def _check(old: str, new: str, value: Any, expect_absent: bool = False) -> None:
    a = json.loads(old.lstrip("\ufeff"))
    b = json.loads(new.lstrip("\ufeff"))
    if _without_key(a) != _without_key(b) or list(_without_key(a)) != list(_without_key(b)):
        raise SettingsError("edit would change keys other than %s" % KEY)
    if expect_absent:
        if KEY in b:
            raise SettingsError("key still present after removal")
    elif b.get(KEY) != value:
        raise SettingsError("value mismatch after edit")


# ---------------------------------------------------------------- file level

def _read(path: Path) -> str:
    with open(path, encoding="utf-8", newline="") as fh:
        return fh.read()


def _commit(path: Path, before: str, after: str) -> None:
    if after == before:
        return
    # Abort if someone else changed the file while we were working.
    if _read(path) != before:
        raise SettingsError("settings.json changed during the update; will retry next time")
    fsutil.atomic_write_text(path, after)


def ensure_backup(path: Path, text: str, ours: Optional[List[str]] = None) -> None:
    """Save the user's original spinnerVerbs (or its absence) once.

    If the current value is the list spinnolingo itself last wrote, it is not
    the user's original and is not backed up.
    """
    bp = paths.backup_path()
    if bp.exists():
        return
    raw = get_raw(text)
    if raw is not None and ours is not None:
        try:
            if json.loads(raw).get("verbs") == ours:
                raw = None
        except (ValueError, AttributeError):
            pass
    fsutil.write_json(bp, {
        "settings_path": str(path),
        "had_key": raw is not None,
        "raw": raw,
    })


def write_verbs(verbs: List[str], ours: Optional[List[str]] = None) -> str:
    """Back up once, then set spinnerVerbs. Returns a status string."""
    path = paths.settings_path()
    try:
        if not path.exists():
            return "skip: %s does not exist" % path
        if not os.access(path, os.W_OK):
            return "skip: %s is not writable" % path
        before = _read(path)
        ensure_backup(path, before, ours)
        after = set_value(before, {"mode": "replace", "verbs": verbs})
        _commit(path, before, after)
        return "ok: wrote %d word%s" % (len(verbs), "" if len(verbs) == 1 else "s")
    except (OSError, SettingsError, ValueError) as e:
        return "skip: %s" % e


def forget_backup() -> None:
    """Drop the backup so the next write backs up the current value."""
    try:
        paths.backup_path().unlink()
    except FileNotFoundError:
        pass


def _valid_backup(backup: Any) -> bool:
    return (isinstance(backup, dict) and isinstance(backup.get("had_key"), bool)
            and (not backup["had_key"] or isinstance(backup.get("raw"), str)))


def restore(ours: Optional[List[str]] = None) -> str:
    """Put back what was there before spinnolingo's first write.

    ours is the verbs list spinnolingo last wrote. If spinnerVerbs no longer
    holds it, someone else changed it after spinnolingo did, and the file is
    left alone. Returns "ok: ..." only when the original spinner is back.
    """
    bp = paths.backup_path()
    backup = fsutil.read_json(bp)
    path = Path(backup["settings_path"]) if isinstance(backup, dict) and backup.get("settings_path") \
        else paths.settings_path()
    try:
        before = _read(path)
        raw = get_raw(before)
        current = json.loads(raw).get("verbs") if raw else None
    except (OSError, SettingsError, ValueError, AttributeError) as e:
        return "error: cannot read %s: %s" % (path, e)
    ours_present = ours is not None and current == ours
    if ours is not None and not ours_present and raw is not None:
        return ("error: spinnerVerbs was changed outside spinnolingo after its last write, "
                "so it was left as is. The value from before setup is in %s." % bp)
    try:
        if _valid_backup(backup):
            after = set_raw(before, backup["raw"]) if backup["had_key"] else remove(before)
            _commit(path, before, after)
            bp.unlink()
            return "ok: restored original spinner in %s" % path
        if ours_present:
            _commit(path, before, remove(before))
            return ("error: the backup at %s is missing or unreadable, so spinnolingo removed "
                    "its own words and Claude Code's default spinner is back. If you had custom "
                    "spinner words before setup, set them again by hand." % bp)
        return "ok: nothing to restore"
    except (OSError, SettingsError, ValueError) as e:
        return "error: could not restore %s: %s" % (path, e)
