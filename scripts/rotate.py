#!/usr/bin/env python3
"""Hook entry point (SessionStart / UserPromptSubmit).

Prints nothing (hook stdout would be added to Claude's context), always
exits 0 (never blocks a prompt), and logs to ~/.claude/spinnolingo/spinnolingo.log.
Usage: rotate.py session|prompt
"""

import os
import sys


def main() -> int:
    event = sys.argv[1] if len(sys.argv) > 1 else "prompt"
    try:
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from spinnolingo import engine, fsutil

        status, _ = engine.rotate_now(event)
        if os.environ.get("SPINNOLINGO_DEBUG") or not status.startswith(
                ("ok", "skip: not enabled", "skip: word still waiting")):
            fsutil.log("%s: %s" % (event, status))
    except BaseException as e:  # noqa: BLE001 - a hook must never fail loudly
        try:
            from spinnolingo import fsutil

            fsutil.log("%s: error %r" % (event, e))
        except BaseException:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
