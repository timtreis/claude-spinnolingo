import random

from spinnolingo import scheduler as sch
from spinnolingo.config import DEFAULTS
from spinnolingo.packs import Entry

DAY = sch.DAY
T0 = 1_800_000_000.0
ENTRIES = [Entry("w%d" % i, "t%d" % i, i + 1, "noun") for i in range(200)]


def cfg(**kw):
    c = dict(DEFAULTS)
    c.update(kw)
    return c


def run(n, st, c=None, t=T0, seed=0):
    rng = random.Random(seed)
    return [sch.next_word(ENTRIES, st, c or cfg(), t + i, rng) for i in range(n)]


def test_one_word_per_turn_and_first_word_is_new_with_translation():
    st = {}
    assert sch.next_word(ENTRIES, st, cfg(), T0, random.Random(0)) == "w0 (t0)"
    assert st["cards"] == {"w0|noun": [0, T0, 1]}
    assert st["new_today"] == 1


def test_ask_is_followed_by_reveal():
    st = {}
    words = run(60, st)
    for a, b in zip(words, words[1:]):
        if "(" not in a:  # a question...
            assert b == "%s (%s)" % (a, "t" + a[1:])  # ...is answered on the next turn


def test_every_shown_word_is_counted_exactly_once():
    st = {}
    words = run(80, st)
    assert sum(c[2] for c in st["cards"].values()) == len(words)


def test_new_words_in_rank_order_and_daily_cap():
    st = {}
    words = run(200, st, cfg(new_per_day=7))
    assert len(st["cards"]) == 7
    assert sorted(st["cards"]) == sorted("w%d|noun" % i for i in range(7))
    assert st["new_today"] == 7
    run(40, st, cfg(new_per_day=7), t=T0 + DAY + 60)
    assert len(st["cards"]) > 7  # the cap resets the next day


def test_new_words_keep_coming_while_reviews_are_due():
    st = {"cards": {e.key: [1, T0 - 2 * DAY, 1] for e in ENTRIES[:100]}}
    run(100, st, cfg(new_per_day=1000))
    new = len(st["cards"]) - 100
    assert 10 <= new <= 40  # about NEW_SHARE of the non-reveal turns


def test_promotion_follows_intervals():
    st = {"cards": {ENTRIES[0].key: [0, T0, 1]}}
    one = [ENTRIES[0]]
    c = cfg(new_per_day=0)
    assert sch.next_word(one, st, c, T0 + 1) == "w0"          # box 0 is due at once: ask
    assert st["cards"]["w0|noun"][0] == 1
    assert sch.next_word(one, st, c, T0 + 2) == "w0 (t0)"     # reveal
    sch.next_word(one, st, c, T0 + 3600)                       # box 1 not due: early review
    assert st["cards"]["w0|noun"][0] == 1
    st.pop("reveal", None)
    sch.next_word(one, st, c, T0 + 1 + DAY + 1)                # due after a day: promoted
    assert st["cards"]["w0|noun"][0] == 2


def test_box_capped():
    st = {"cards": {ENTRIES[0].key: [sch.MAX_BOX, T0 - 400 * DAY, 9]}}
    sch.next_word(ENTRIES[:1], st, cfg(new_per_day=0), T0)
    assert st["cards"][ENTRIES[0].key][0] == sch.MAX_BOX


def test_low_boxes_asked_more_often():
    rng = random.Random(42)
    low = [(Entry("a%d" % i, "x", i + 1), [0, 0, 0]) for i in range(50)]
    high = [(Entry("b%d" % i, "x", i + 51), [5, 0, 0]) for i in range(50)]
    counts = {"a": 0, "b": 0}
    for _ in range(3000):
        counts[sch._pick_weighted(low + high, rng)[0].word[0]] += 1
    assert counts["a"] > 3 * counts["b"]


def test_start_rank_skips_known_words():
    st = {}
    run(30, st, cfg(start_rank=50))
    assert all(int(k[1:].split("|")[0]) >= 49 for k in st["cards"])
    s = sch.stats(ENTRIES, st, start_rank=50)
    assert s["skipped"] == 49 and s["total_words"] == 151


def test_nothing_to_show():
    assert sch.next_word(ENTRIES, {}, cfg(new_per_day=0), T0) is None


def test_reveal_of_word_no_longer_in_pack_is_dropped():
    st = {"cards": {"gone|noun": [1, T0, 1]}, "reveal": "gone|noun"}
    w = sch.next_word(ENTRIES, st, cfg(), T0)
    assert w == "w0 (t0)" and "reveal" not in st


def test_format():
    assert sch.fmt(Entry("aprender", "to learn", 1), True) == "aprender (to learn)"
    assert sch.fmt(Entry("aprender", "to learn", 1), False) == "aprender"


def test_clock_going_backwards_is_harmless():
    st = {}
    run(5, st)
    assert run(5, st, t=T0 - 10 * DAY)
