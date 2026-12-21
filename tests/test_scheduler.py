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


def test_first_rotation_introduces_new_words_in_rank_order():
    st = {}
    words = sch.rotate(ENTRIES, st, cfg(translation_probability=0.0), T0, random.Random(0))
    assert sorted(words, key=lambda w: int(w[1:])) == ["w%d" % i for i in range(20)]
    assert st["new_today"] == 20
    assert all(st["cards"][e.key][0] == 0 for e in ENTRIES[:20])


def test_daily_cap_on_new_words():
    st = {}
    c = cfg(new_per_day=30)
    sch.rotate(ENTRIES, st, c, T0, random.Random(0))
    sch.rotate(ENTRIES, st, c, T0 + 60, random.Random(1))
    sch.rotate(ENTRIES, st, c, T0 + 120, random.Random(2))
    assert len(st["cards"]) == 30
    assert st["new_today"] == 30
    # next day the cap resets
    sch.rotate(ENTRIES, st, c, T0 + DAY + 1, random.Random(3))
    assert len(st["cards"]) > 30


def test_due_words_promote_and_respect_intervals():
    st = {}
    c = cfg(words_per_rotation=5, new_per_day=5)
    sch.rotate(ENTRIES, st, c, T0, random.Random(0))
    # box 0 has interval 0, so the next rotation promotes them to box 1
    sch.rotate(ENTRIES, st, c, T0 + 1, random.Random(0))
    boxes = [st["cards"][e.key][0] for e in ENTRIES[:5]]
    assert boxes == [1] * 5
    # box 1 is not due within a day: shown early, but not promoted
    sch.rotate(ENTRIES, st, c, T0 + 3600, random.Random(0))
    assert [st["cards"][e.key][0] for e in ENTRIES[:5]] == [1] * 5
    sch.rotate(ENTRIES, st, cfg(words_per_rotation=50, new_per_day=0), T0 + DAY + 2, random.Random(0))
    assert [st["cards"][e.key][0] for e in ENTRIES[:5]] == [2] * 5


def test_box_capped():
    st = {"cards": {ENTRIES[0].key: [sch.MAX_BOX, T0 - 400 * DAY, 9]}, "day": "x"}
    sch.rotate(ENTRIES[:1], st, cfg(), T0, random.Random(0))
    assert st["cards"][ENTRIES[0].key][0] == sch.MAX_BOX


def test_new_words_keep_a_share_when_many_are_due():
    st = {"cards": {e.key: [1, T0 - 2 * DAY, 1] for e in ENTRIES[:100]}}
    words = sch.rotate(ENTRIES, st, cfg(translation_probability=0.0), T0, random.Random(0))
    assert len(words) == 20
    new = [w for w in words if int(w[1:]) >= 100]
    assert len(new) == 5


def test_low_boxes_sampled_more_often():
    rng = random.Random(42)
    low = [(Entry("a%d" % i, "x", i + 1), [0, 0, 0]) for i in range(50)]
    high = [(Entry("b%d" % i, "x", i + 51), [5, 0, 0]) for i in range(50)]
    counts = {"a": 0, "b": 0}
    for _ in range(300):
        for e, _c in sch._weighted_sample(low + high, 10, rng):
            counts[e.word[0]] += 1
    assert counts["a"] > 2 * counts["b"]


def test_translation_probability():
    st = {}
    always = sch.rotate(ENTRIES, st, cfg(translation_probability=1.0), T0, random.Random(0))
    assert all("(" in w for w in always)
    never = sch.rotate(ENTRIES, {}, cfg(translation_probability=0.0), T0, random.Random(0))
    assert not any("(" in w for w in never)


def test_format():
    assert sch.fmt(Entry("aprender", "to learn", 1), True) == "aprender (to learn)"
    assert sch.fmt(Entry("aprender", "to learn", 1), False) == "aprender"


def test_stats():
    st = {}
    sch.rotate(ENTRIES, st, cfg(), T0, random.Random(0))
    s = sch.stats(ENTRIES, st)
    assert s["words_seen"] == 20 and s["words_unseen"] == 180 and s["boxes"][0] == 20


def test_clock_going_backwards_is_harmless():
    st = {}
    sch.rotate(ENTRIES, st, cfg(), T0, random.Random(0))
    words = sch.rotate(ENTRIES, st, cfg(), T0 - 10 * DAY, random.Random(0))
    assert words
