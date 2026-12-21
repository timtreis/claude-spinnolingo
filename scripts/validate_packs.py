#!/usr/bin/env python3
"""Validate language packs.

Usage: validate_packs.py [PACK_FOLDER ...]   (default: every folder in decks/)
Exit code 1 if any pack has problems.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spinnolingo import packs, paths  # noqa: E402


def main(argv):
    folders = [Path(a) for a in argv] or sorted(
        d for d in paths.builtin_decks_dir().iterdir() if d.is_dir())
    failed = 0
    for folder in folders:
        problems = packs.validate(folder)
        if problems:
            failed += 1
            print("FAIL %s (%d problems)" % (folder, len(problems)))
            for p in problems[:50]:
                print("  - " + p)
            if len(problems) > 50:
                print("  ... and %d more" % (len(problems) - 50))
        else:
            entries, _ = packs.read_words(folder / "words.tsv")
            print("ok   %s (%d words)" % (folder, len(entries)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
