import json

import pytest

from spinnolingo import packs, paths

ROOT = paths.PLUGIN_ROOT
META = {
    "schema_version": 1,
    "id": "en-es",
    "target": "es",
    "gloss": "en",
    "name": "Spanish for English speakers",
    "version": "1.0.0",
    "license": "CC-BY-SA-4.0",
    "sources": [{"name": "Wiktionary", "url": "https://en.wiktionary.org", "license": "CC-BY-SA-4.0"}],
    "maintainers": [{"name": "Someone"}],
}
TSV = "word\ttranslation\trank\tpart_of_speech\nser\tto be\t1\tverb\ncasa\thouse\t2\tnoun\n"


def make(tmp_path, meta=META, tsv=TSV, name=None):
    d = tmp_path / (name or meta.get("id", "x"))
    d.mkdir()
    (d / "pack.json").write_text(json.dumps(meta), encoding="utf-8")
    if tsv is not None:
        (d / "words.tsv").write_text(tsv, encoding="utf-8")
    return d


def test_valid_pack(tmp_path):
    assert packs.validate(make(tmp_path)) == []


def test_minimal_columns(tmp_path):
    assert packs.validate(make(tmp_path, tsv="word\ttranslation\trank\nser\tto be\t1\n")) == []


@pytest.mark.parametrize("change, message", [
    ({"license": None}, "license"),
    ({"license": "Proprietary"}, "license"),
    ({"target": "xx"}, "ISO 639-1"),
    ({"gloss": "es"}, "differ"),
    ({"id": "es-en"}, "id must be"),
    ({"version": "1.0"}, "version"),
    ({"sources": []}, "sources"),
    ({"maintainers": [{}]}, "maintainers"),
    ({"extra": 1}, "unknown field"),
])
def test_bad_meta(tmp_path, change, message):
    meta = dict(META)
    for k, v in change.items():
        if v is None:
            meta.pop(k)
        else:
            meta[k] = v
    problems = packs.validate(make(tmp_path, meta, name="en-es"))
    assert any(message in p for p in problems), problems


def test_folder_must_match_id(tmp_path):
    assert any("folder name" in p for p in packs.validate(make(tmp_path, name="wrong")))


@pytest.mark.parametrize("tsv, message", [
    ("word\ttranslation\n", "header"),
    ("word\ttranslation\trank\tcolour\n", "unknown column"),
    ("word\ttranslation\trank\nser\t\t1\n", "empty translation"),
    ("word\ttranslation\trank\nser\tto be\n", "columns"),
    ("word\ttranslation\trank\nser\tto be\tone\n", "rank"),
    ("word\ttranslation\trank\nser\tto be\t0\n", "rank"),
    ("word\ttranslation\trank\n ser\tto be\t1\n", "spaces"),
    ("word\ttranslation\trank\n" + "a" * 25 + "\tx\t1\n", "word longer"),
    ("word\ttranslation\trank\nser\t" + "x" * 29 + "\t1\n", "translation longer"),
    ("word\ttranslation\trank\nla\tthe (f.)\t1\n", "parentheses"),
    ("word\ttranslation\trank\nser\tto be\t1\nser\tto be\t2\n", "duplicate word"),
    ("word\ttranslation\trank\nser\tto be\t1\nestar\tto be\t1\n", "duplicate rank"),
    ("word\ttranslation\trank\tpart_of_speech\nser\tto be\t1\tthing\n", "part_of_speech"),
    ("word\ttranslation\trank\n", "no entries"),
    ("word\ttranslation\trank\nser\tto be\t1\n\n", "blank line"),
])
def test_bad_words(tmp_path, tsv, message):
    problems = packs.validate(make(tmp_path, tsv=tsv))
    assert any(message in p for p in problems), problems


def test_homographs_allowed_with_different_pos(tmp_path):
    tsv = "word\ttranslation\trank\tpart_of_speech\nvino\twine\t1\tnoun\nvino\the came\t2\tverb\n"
    assert packs.validate(make(tmp_path, tsv=tsv)) == []


def test_user_pack_overrides_builtin(sandbox, tmp_path):
    user = paths.user_decks_dir()
    user.mkdir(parents=True)
    make(user, tsv="word\ttranslation\trank\nhola\thello\t1\n")
    pack = packs.load("en-es")
    assert pack.path.parent == user
    assert [e.word for e in pack.entries] == ["hola"]


def test_lenient_load_skips_bad_rows(sandbox):
    user = paths.user_decks_dir()
    user.mkdir(parents=True)
    make(user, tsv="word\ttranslation\trank\nhola\thello\t1\nbad\t\t2\nadiós\tgoodbye\t3\n")
    assert [e.word for e in packs.load("en-es").entries] == ["hola", "adiós"]


def test_schema_agrees_with_validator(tmp_path):
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((ROOT / "schema" / "pack.schema.json").read_text())
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.validate(META, schema)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(dict(META, license="Proprietary"), schema)
    assert sorted(schema["properties"]["license"]["enum"]) == sorted(packs.ALLOWED_LICENSES)


def test_builtin_packs_are_valid():
    decks = ROOT / "decks"
    folders = [d for d in decks.iterdir() if d.is_dir()] if decks.is_dir() else []
    for d in folders:
        assert packs.validate(d) == [], d
