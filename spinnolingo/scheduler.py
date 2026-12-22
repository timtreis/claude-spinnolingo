"""Leitner-style spaced exposure, one word per turn.

Claude Code shows exactly one spinner word per turn, and every turn (in any
window) runs the hook once. So spinnolingo writes one word per turn. In a
single window each written word is shown exactly once; with several windows
a word can be shown twice or not at all, which evens out over many turns. Each word is shown with its translation, so it makes sense
on its own in whichever window it appears.

Each turn shows either the next unseen word in frequency order (new) or a
word that is due for review.

Seen words sit in boxes 0..5. Box b is due again INTERVAL_DAYS[b] days after
it was last shown. Showing a due word moves it up one box. New words enter
box 0, which is due immediately, so a new word comes back soon after it is
introduced. New words come in with probability NEW_SHARE per turn (always
when nothing is due), up to a daily cap. Words ranked below the user's
starting level are never shown.

Caveat: Claude Code cannot tell whether the user read or knew a word, so a
word is never moved down. This schedules exposure, not graded recall.

State per pack:
    {"cards": {"<word>|<pos>": [box, last_shown_unix, times_shown]},
     "day": "YYYY-MM-DD", "new_today": int, "last": "<word>|<pos>"}
"""

from __future__ import annotations

import random
import time
from typing import Dict, Optional, Sequence

from .packs import Entry

INTERVAL_DAYS = (0, 1, 3, 7, 14, 30)
MAX_BOX = len(INTERVAL_DAYS) - 1
DAY = 86400.0
NEW_SHARE = 0.3


def is_due(card: list, now: float) -> bool:
    return now - card[1] >= INTERVAL_DAYS[min(card[0], MAX_BOX)] * DAY


def fmt(entry: Entry) -> str:
    return "%s (%s)" % (entry.word, entry.translation)


def _pick_weighted(items, rng: random.Random):
    """One (entry, card) pair, weight 1/(box+1): lower boxes come up more often."""
    weights = [1.0 / (c[0] + 1) for _, c in items]
    return rng.choices(items, weights=weights, k=1)[0]


def next_word(entries: Sequence[Entry], pstate: Dict, cfg: Dict, now: float = None,
              rng: random.Random = None) -> Optional[str]:
    """Like next_entry, formatted as "word (translation)"."""
    e = next_entry(entries, pstate, cfg, now, rng)
    return fmt(e) if e else None


def next_entry(entries: Sequence[Entry], pstate: Dict, cfg: Dict, now: float = None,
               rng: random.Random = None) -> Optional[Entry]:
    """Choose the word for the next turn and update pstate in place.

    entries must be sorted by rank. Returns None if there is nothing to show.
    """
    now = time.time() if now is None else now
    rng = rng or random.Random()
    cards = pstate.setdefault("cards", {})
    today = time.strftime("%Y-%m-%d", time.localtime(now))
    if pstate.get("day") != today:
        pstate["day"] = today
        pstate["new_today"] = 0

    start = int(cfg.get("start_rank", 1))
    pool = [e for e in entries if e.rank >= start]
    due, waiting = [], []
    previous = pstate.get("last")
    for e in pool:
        c = cards.get(e.key)
        if c is not None and e.key != previous:  # never the same word twice in a row
            (due if is_due(c, now) else waiting).append((e, c))

    new_left = int(pstate.get("new_today", 0)) < int(cfg["new_per_day"])
    fresh = next((e for e in pool if e.key not in cards), None) if new_left else None

    # Introduce a new word.
    if fresh is not None and (not due or rng.random() < NEW_SHARE):
        cards[fresh.key] = [0, now, 1]
        pstate["last"] = fresh.key
        pstate["new_today"] = int(pstate.get("new_today", 0)) + 1
        return fresh

    # Show a due word (promote it), or review early if nothing is due.
    if due:
        e, c = _pick_weighted(due, rng)
        c[0] = min(c[0] + 1, MAX_BOX)
        c[1] = now
    elif waiting:
        e, c = _pick_weighted(waiting, rng)
    else:
        # Only the previous word is left: showing it again beats showing nothing.
        e = next((x for x in pool if x.key == previous), None)
        if e is None or previous not in cards:
            return None
        c = cards[previous]
        if is_due(c, now):
            c[0] = min(c[0] + 1, MAX_BOX)
            c[1] = now
    c[2] += 1
    pstate["last"] = e.key
    return e


def stats(entries: Sequence[Entry], pstate: Dict, start_rank: int = 1) -> Dict:
    cards = pstate.get("cards", {})
    pool = [e for e in entries if e.rank >= start_rank]
    keys = {e.key for e in pool}
    boxes = [0] * (MAX_BOX + 1)
    shown = 0
    for k, c in cards.items():
        if k in keys:
            boxes[min(c[0], MAX_BOX)] += 1
            shown += c[2]
    seen = sum(boxes)
    return {
        "total_words": len(pool),
        "skipped": len(entries) - len(pool),
        "words_seen": seen,
        "words_unseen": len(pool) - seen,
        "times_shown": shown,
        "boxes": boxes,
        "new_today": pstate.get("new_today", 0) if pstate.get("day") == time.strftime("%Y-%m-%d") else 0,
    }
