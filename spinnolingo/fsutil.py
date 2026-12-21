"""Small file helpers: atomic writes, tolerant JSON reads, a quiet logger."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from contextlib import contextmanager
from typing import Any, Iterator

from . import paths


def atomic_write_text(path: Path, text: str) -> None:
    """Write text to path via a temp file in the same folder plus os.replace.

    Symlinks are followed so a dotfiles-managed settings.json stays a symlink.
    The original file mode is kept.
    """
    target = Path(os.path.realpath(path))
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        mode = target.stat().st_mode & 0o7777
    except FileNotFoundError:
        mode = None
    # Unique temp name in the same folder (tempfile is slow to import).
    tmp = str(target.parent / (".%s.spinnolingo-%d-%d.tmp" % (target.name, os.getpid(), time.time_ns())))
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        if mode is not None:
            os.chmod(tmp, mode)
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_json(path: Path, default: Any = None) -> Any:
    """Return parsed JSON, or default if the file is missing or unreadable."""
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def write_json(path: Path, data: Any) -> None:
    atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def log(message: str) -> None:
    """Append one line to the log. Never raises, never prints."""
    try:
        p = paths.log_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        # Keep the log small: truncate when it passes ~256 KB.
        if p.exists() and p.stat().st_size > 256_000:
            p.write_text("", encoding="utf-8")
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(time.strftime("%Y-%m-%d %H:%M:%S ") + message + "\n")
    except Exception:
        pass


@contextmanager
def locked(path: Path, timeout: float = 2.0) -> Iterator[bool]:
    """Hold an exclusive lock on path for the duration of the block.

    Yields True if the lock was taken, False if it timed out. On systems
    without fcntl (Windows) it yields True without locking.
    """
    try:
        import fcntl
    except ImportError:
        yield True
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_RDWR | os.O_CREAT, 0o600)
    try:
        deadline = time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    yield False
                    return
                time.sleep(0.01)
        try:
            yield True
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)
