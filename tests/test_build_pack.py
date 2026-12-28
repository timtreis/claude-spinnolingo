import sys
from collections import Counter

from spinnolingo import paths

sys.path.insert(0, str(paths.PLUGIN_ROOT / "tools"))
import build_pack as bp  # noqa: E402


def test_shorten():
    assert bp.shorten("(transitive) to learn, to study") == "to learn"
    assert bp.shorten("free, without charge") == "free"
    assert bp.shorten("a house; home") == "house"
    assert bp.shorten("favor/favour") == "favor"
    assert bp.shorten("the morning.") == "morning"


def test_ud_readings_split_and_lemmatize():
    ud = {"fue": Counter({("ser", "verb", ""): 90, ("ir", "verb", ""): 10}),
          "la": Counter({("el", "det", ""): 98, ("él", "pron", ""): 2})}
    assert dict(bp.readings("fue", ud, {}, {})) == {("ser", "verb"): 0.9, ("ir", "verb"): 0.1}
    # articles keep their surface form; readings under 5% are ignored
    assert dict(bp.readings("la", ud, {}, {})) == {("la", "det"): 0.98}


def test_wiktionary_fallback_prefers_frequent_lemma():
    wikt = {"vivas": [{"w": "vivas", "pos": "verb", "s": [{"g": "", "t": ["form-of"], "f": ["vivir"]}]},
                      {"w": "vivas", "pos": "verb", "s": [{"g": "", "t": ["form-of"], "f": ["vivar"]}]}]}
    freq_of = {"vivir": 5000, "vivar": 3}
    assert bp.readings("vivas", {}, wikt, freq_of) == [(("vivir", "verb"), 1.0)]


def test_offensive_main_sense_dropped():
    entries = [{"w": "x", "pos": "noun", "s": [{"g": "bad", "t": ["vulgar"], "f": []}]}]
    assert bp.pick_gloss(entries, "noun") is False


def test_sentence_filter():
    import build_sentences as bs

    assert bs.plausible("Es mi casa.", "It's my house.")
    assert not bs.plausible("Hola.", "Hi.")                                  # fewer than 3 words
    assert not bs.plausible("Está con Tom.", "He is with Tom.")              # name inside
    # a name at the start is removed later: every word must be in the pack
    assert not bs.plausible("Lo voy a matar.", "I'm going to kill him.")     # violence
    assert not bs.plausible("Quiero ir a casa de mi madre mañana por la tarde.", "I want to go.")
    assert not bs.plausible("Es (mi) casa.", "It's my house.")               # parentheses
