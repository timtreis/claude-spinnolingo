import json
import os
import subprocess
import sys

import pytest

from spinnolingo import config, engine, packs, paths

ROOT = paths.PLUGIN_ROOT
META = {
    "schema_version": 1, "id": "en-es", "target": "es", "gloss": "en", "name": "Test",
    "version": "1.0.0", "license": "CC0-1.0", "sources": [{"name": "t", "license": "CC0-1.0"}],
    "maintainers": [{"name": "t"}],
}
WORDS = "word\ttranslation\trank\ncasa\thouse\t1\nperro\tdog\t2\ngato\tcat\t3\n"
HEADER = "word\tsentence\ttranslation\tsource\n"


def make(folder, sentences):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "pack.json").write_text(json.dumps(META), encoding="utf-8")
    (folder / "words.tsv").write_text(WORDS, encoding="utf-8")
    if sentences is not None:
        (folder / "sentences.tsv").write_text(sentences, encoding="utf-8")
    return folder


def test_valid_sentences(tmp_path):
    d = make(tmp_path / "en-es", HEADER + "casa\tEs mi casa.\tIt's my house.\ttatoeba:1/2\n")
    assert packs.validate(d) == []


@pytest.mark.parametrize("rows, message", [
    ("casa\tEs mi casa.\tIt's my house.\n", "columns"),
    ("casa\tEs mi casa.\t\ttatoeba:1/2\n", "empty translation"),
    ("casa\tEsta es la casa grande de mi familia.\tThis is my family's big house.\tt\n", "longer than"),
    ("casa\tEs (mi) casa.\tIt's my house.\tt\n", "parentheses"),
    ("mesa\tEs mi mesa.\tIt's my table.\tt\n", "not in words.tsv"),
    ("casa\tEs mi casa.\tIt's my house.\tt\ncasa\tEs mi casa.\tMy house.\tt\n", "duplicate sentence"),
])
def test_bad_sentences(tmp_path, rows, message):
    problems = packs.validate(make(tmp_path / "en-es", HEADER + rows))
    assert any(message in p for p in problems), problems


def test_bad_header(tmp_path):
    problems = packs.validate(make(tmp_path / "en-es", "sentence\ttranslation\n"))
    assert any("header" in p for p in problems)


def test_sentences_for_only_returns_that_word(sandbox):
    d = make(paths.user_decks_dir() / "en-es", HEADER
             + "casa\tEs mi casa.\tIt's my house.\tt\n"
             + "casa\tVoy a casa.\tI'm going home.\tt\n"
             + "perro\tEs mi perro.\tIt's my dog.\tt\n")
    pack = packs.load("en-es")
    assert pack.path == d
    assert [s.text for s in packs.sentences_for(pack, "casa")] == ["Es mi casa.", "Voy a casa."]
    assert packs.sentences_for(pack, "gato") == []


def test_builtin_sentence_length_budget():
    path = ROOT / "decks" / "en-es" / "sentences.tsv"
    if path.exists():
        rows = [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()[1:]]
        assert rows and all(len(r[1]) + len(r[2]) + 3 <= packs.MAX_SENTENCE_DISPLAY for r in rows)


@pytest.fixture
def sentence_pack(sandbox):
    make(paths.user_decks_dir() / "en-es", HEADER
         + "casa\tEs mi casa.\tIt's my house.\tt\n"
         + "casa\tVoy a casa.\tI'm going home.\tt\n")
    sandbox["settings"].write_text("{}", encoding="utf-8")
    return sandbox


def verbs(sandbox):
    return json.loads(sandbox["settings"].read_text(encoding="utf-8"))["spinnerVerbs"]["verbs"]


def run(*args):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "cli.py"), *args],
                          capture_output=True, text=True, env=os.environ.copy(), timeout=30)


def test_sentence_mode_shows_a_sentence_and_falls_back_to_words(sentence_pack):
    assert run("setup", "--mode", "sentence", "--new-per-day", "3").returncode == 0
    shown = [verbs(sentence_pack)[0]]
    for _ in range(12):
        engine.rotate_now("turn")
        shown.append(verbs(sentence_pack)[0])
    assert shown[0] in ("Es mi casa. (It's my house.)", "Voy a casa. (I'm going home.)")
    assert {"Es mi casa. (It's my house.)", "Voy a casa. (I'm going home.)"} <= set(shown)  # rotates
    assert {"perro (dog)", "gato (cat)"} <= set(shown)  # no sentences: the word is shown


def test_word_mode_ignores_sentences(sentence_pack):
    assert run("setup").returncode == 0
    assert verbs(sentence_pack) == ["casa (house)"]
    assert config.load()["mode"] == "word"


def test_invalid_mode_rejected(sentence_pack):
    r = run("setup", "--mode", "paragraph")
    assert r.returncode != 0
