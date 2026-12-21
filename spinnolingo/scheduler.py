"""Leitner-style spaced exposure.

Every word that has been shown sits in a box 0..5. Box b becomes due again
INTERVAL_DAYS[b] days after it was last shown. When a due word is put on the
spinner it moves up one box. New words enter box 0 in frequency order, limited
by a daily cap.

Caveat: Claude Code gives no feedback about which spinner words a user read or
knew, so a word is never demoted. This schedules exposure, not graded recall.

State per pack (kept compact because it is read on every prompt):
    {"cards": {"<word>|<pos>": [box, last_shown_unix, times_shown]},
     "day": "YYYY-MM-DD", "new_today": int}
"""

from __future__ import annotations

import random
import time
from typing import Dict, List, Sequence, Tuple

from .packs import Entry

INTERVAL_DAYS = (0, 1, 3, 7, 14, 30)
MAX_BOX = len(INTERVAL_DAYS) - 1
DAY = 86400.0


def _weighted_sample(items: Sequence[Tuple[Entry, list]], k: int, rng: random.Random) -> List[Tuple[Entry, list]]:
    """Sample k items without replacement, weight 1/(box+1) (Efraimidis-Spirakis)."""
    if k <= 0:
        return []
    # key = u ** (1 / w) with w = 1 / (box + 1)
    keyed = [(rng.random() ** (c[0] + 1), (e, c)) for e, c in items]
    keyed.sort(key=lambda t: t[0], reverse=True)
    return [item for _, item in keyed[:k]]


def is_due(card: list, now: float) -> bool:
    box, last = card[0], card[1]
    return now - last >= INTERVAL_DAYS[min(box, MAX_BOX)] * DAY


def fmt(entry: Entry, show_translation: bool) -> str:
    return "%s (%s)" % (entry.word, entry.translation) if show_translation else entry.word


def rotate(entries: Sequence[Entry], pstate: Dict, cfg: Dict, now: float = None,
           rng: random.Random = None) -> List[str]:
    """Pick the next spinner words and update pstate in place.

    entries must be sorted by rank (most frequent first).
    """
    now = time.time() if now is None else now
    rng = rng or random.Random()
    n = int(cfg["words_per_rotation"])
    cards = pstate.setdefault("cards", {})
    today = time.strftime("%Y-%m-%d", time.localtime(now))
    if pstate.get("day") != today:
        pstate["day"] = today
        pstate["new_today"] = 0

    due, waiting = [], []
    for e in entries:
        c = cards.get(e.key)
        if c is not None:
            (due if is_due(c, now) else waiting).append((e, c))

    # Reviews come first, but a quarter of the slots stay open for new words.
    remaining_new = max(0, int(cfg["new_per_day"]) - int(pstate.get("new_today", 0)))
    n_new = min(remaining_new, max(n - len(due), n // 4))
    new = [e for e in entries if e.key not in cards][:n_new]

    picked_due = _weighted_sample(due, n - len(new), rng)
    # If there is still room, review not-yet-due words early (no promotion).
    picked_early = _weighted_sample(waiting, n - len(new) - len(picked_due), rng)

    for e in new:
        cards[e.key] = [0, now, 1]
    pstate["new_today"] = int(pstate.get("new_today", 0)) + len(new)
    for e, c in picked_due:
        c[0] = min(c[0] + 1, MAX_BOX)
        c[1] = now
        c[2] += 1
    for e, c in picked_early:
        c[2] += 1

    p = float(cfg["translation_probability"])
    chosen = new + [e for e, _ in picked_due] + [e for e, _ in picked_early]
    words = [fmt(e, rng.random() < p) for e in chosen]
    rng.shuffle(words)
    return words


def stats(entries: Sequence[Entry], pstate: Dict) -> Dict:
    cards = pstate.get("cards", {})
    keys = {e.key for e in entries}
    boxes = [0] * (MAX_BOX + 1)
    shown = 0
    for k, c in cards.items():
        if k in keys:
            boxes[min(c[0], MAX_BOX)] += 1
            shown += c[2]
    seen = sum(boxes)
    return {
        "total_words": len(entries),
        "words_seen": seen,
        "words_unseen": len(entries) - seen,
        "times_shown": shown,
        "boxes": boxes,
        "new_today": pstate.get("new_today", 0) if pstate.get("day") == time.strftime("%Y-%m-%d") else 0,
    }
