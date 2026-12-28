import json
import os

import pytest

from spinnolingo import settings_io as sio

SAMPLES = [
    '{}',
    '{}\n',
    '{\n  "model": "opus"\n}\n',
    '{\n    "model": "opus",\n    "env": {"A": "1"}\n}',
    '{"model":"opus","permissions":{"allow":["Bash(ls)"]}}',
    '\ufeff{\n\t"theme": "dark"\n}\n',
    '{\n  "spinnerVerbs": {"mode": "append", "verbs": ["Pondering"]},\n  "model": "opus"\n}\n',
    '{\n  "model": "opus",\n  "spinnerVerbs": {\n    "mode": "replace",\n    "verbs": []\n  }\n}\n',
    '{\n  "a": 1,\n  "spinnerVerbs": {"mode": "replace", "verbs": ["x"]},\n  "b": "\\u00e9 \\"q\\""\n}\n',
]

VALUE = {"mode": "replace", "verbs": ["aprender (to learn)", "casa", "ñandú (rhea)"]}


@pytest.mark.parametrize("text", SAMPLES)
def test_set_preserves_everything_else(text):
    new = sio.set_value(text, VALUE)
    a, b = json.loads(text.lstrip("\ufeff")), json.loads(new.lstrip("\ufeff"))
    assert b["spinnerVerbs"] == VALUE
    a.pop("spinnerVerbs", None)
    b.pop("spinnerVerbs")
    assert a == b
    assert new.startswith("\ufeff") == text.startswith("\ufeff")


@pytest.mark.parametrize("text", SAMPLES)
def test_roundtrip_is_byte_exact(text):
    raw = sio.get_raw(text)
    new = sio.set_value(text, VALUE)
    new = sio.set_value(new, {"mode": "replace", "verbs": ["otra"]})
    back = sio.set_raw(new, raw) if raw is not None else sio.remove(new)
    assert back == text


def test_untouched_bytes_outside_value():
    text = '{\n  "z":   [1,2,  3],\n  "spinnerVerbs": {"mode":"append","verbs":["a"]},\n  "y" : true\n}\n'
    new = sio.set_value(text, VALUE)
    assert new.startswith('{\n  "z":   [1,2,  3],\n  "spinnerVerbs": ')
    assert new.endswith(',\n  "y" : true\n}\n')


@pytest.mark.parametrize("bad", ["", "   ", "[]", "{", '{"a": 1,}', '{"a": 1} x', "// c\n{}",
                                 '{"spinnerVerbs": 1, "spinnerVerbs": 2}'])
def test_invalid_json_raises(bad):
    with pytest.raises(sio.SettingsError):
        sio.set_value(bad, VALUE)


def test_write_verbs_missing_file(sandbox):
    status = sio.write_verbs(["a"])
    assert status.startswith("skip")
    assert not sandbox["settings"].exists()


def test_write_verbs_corrupt_file_untouched(sandbox):
    sandbox["settings"].write_text("{not json", encoding="utf-8")
    status = sio.write_verbs(["a"])
    assert status.startswith("skip")
    assert sandbox["settings"].read_text(encoding="utf-8") == "{not json"


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="root ignores permissions")
def test_write_verbs_readonly_file(sandbox):
    sandbox["settings"].write_text("{}", encoding="utf-8")
    sandbox["settings"].chmod(0o444)
    assert sio.write_verbs(["a"]).startswith("skip")


@pytest.mark.parametrize("text", SAMPLES)
def test_backup_restore_roundtrip(sandbox, text):
    s = sandbox["settings"]
    with open(s, "w", encoding="utf-8", newline="") as fh:  # write_text(newline=) is 3.10+
        fh.write(text)
    assert sio.write_verbs(["uno (one)"]).startswith("ok")
    assert sio.write_verbs(["dos (two)"]).startswith("ok")
    assert json.loads(s.read_text(encoding="utf-8").lstrip("\ufeff"))["spinnerVerbs"]["verbs"] == ["dos (two)"]
    assert sio.restore().startswith("ok")
    restored = s.read_text(encoding="utf-8")
    assert restored == text
    assert not (sandbox["home"] / "backup.json").exists()


def test_backup_keeps_first_original(sandbox):
    s = sandbox["settings"]
    s.write_text('{"spinnerVerbs": {"mode": "append", "verbs": ["Mine"]}}', encoding="utf-8")
    sio.write_verbs(["a"])
    # user edits something else in between; restore still keeps their edit
    data = s.read_text(encoding="utf-8").replace("{", '{"model": "opus", ', 1)
    s.write_text(data, encoding="utf-8")
    sio.write_verbs(["b"])
    assert sio.restore().startswith("ok")
    out = json.loads(s.read_text(encoding="utf-8"))
    assert out == {"model": "opus", "spinnerVerbs": {"mode": "append", "verbs": ["Mine"]}}


def test_own_verbs_not_backed_up(sandbox):
    s = sandbox["settings"]
    s.write_text('{"spinnerVerbs": {"mode": "replace", "verbs": ["ours"]}}', encoding="utf-8")
    sio.write_verbs(["new"], ours=["ours"])
    backup = json.loads((sandbox["home"] / "backup.json").read_text())
    assert backup["had_key"] is False


def test_restore_without_backup(sandbox):
    sandbox["settings"].write_text("{}", encoding="utf-8")
    assert sio.restore() == "ok: nothing to restore"


def test_symlink_kept(sandbox):
    real = sandbox["tmp"] / "dotfiles-settings.json"
    real.write_text('{"model": "opus"}', encoding="utf-8")
    sandbox["settings"].symlink_to(real)
    assert sio.write_verbs(["a"]).startswith("ok")
    assert sandbox["settings"].is_symlink()
    assert json.loads(real.read_text())["spinnerVerbs"]["verbs"] == ["a"]


def test_file_mode_preserved(sandbox):
    s = sandbox["settings"]
    s.write_text("{}", encoding="utf-8")
    s.chmod(0o600)
    sio.write_verbs(["a"])
    assert (s.stat().st_mode & 0o777) == 0o600
