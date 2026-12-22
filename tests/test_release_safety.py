"""Regression tests for settings ownership, restore and setup failures."""
import json
import os
import subprocess
import sys
import threading
import time

import pytest

from spinnolingo import config, engine, paths, scheduler

ROOT = paths.PLUGIN_ROOT
META = {
    "schema_version": 1, "id": "en-es", "target": "es", "gloss": "en", "name": "Test",
    "version": "1.0.0", "license": "CC0-1.0", "sources": [{"name": "t", "license": "CC0-1.0"}],
    "maintainers": [{"name": "t"}],
}


@pytest.fixture
def pack(sandbox):
    d = paths.user_decks_dir() / "en-es"
    d.mkdir(parents=True)
    (d / "pack.json").write_text(json.dumps(META), encoding="utf-8")
    rows = "".join("palabra%d\tword%d\t%d\n" % (i, i, i + 1) for i in range(100))
    (d / "words.tsv").write_text("word\ttranslation\trank\n" + rows, encoding="utf-8")
    return d


def run(script, *args):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / script), *args],
                          capture_output=True, text=True, env=os.environ.copy(), timeout=30)


def text(sandbox):
    return sandbox["settings"].read_text(encoding="utf-8")


def spinner(sandbox):
    return json.loads(text(sandbox)).get("spinnerVerbs")


CUSTOM = '{"spinnerVerbs": {"mode": "append", "verbs": ["Mine"]}}'


@pytest.mark.parametrize("original", [
    '{\n  "model": "opus"\n}\n',                                                   # key absent
    '{\n  "model": "opus",\n  "spinnerVerbs": {"mode": "append", "verbs": ["Mine"]}\n}\n',  # customized
])
def test_setup_turns_disable_restores_exactly(sandbox, pack, original):
    sandbox["settings"].write_text(original, encoding="utf-8")
    assert run("cli.py", "setup").returncode == 0
    for _ in range(5):
        run("rotate.py", "turn")
    r = run("cli.py", "disable")
    assert r.returncode == 0, r.stdout
    assert text(sandbox) == original


def test_external_change_is_not_overwritten_while_enabled(sandbox, pack):
    sandbox["settings"].write_text("{}", encoding="utf-8")
    run("cli.py", "setup")
    sandbox["settings"].write_text(CUSTOM, encoding="utf-8")   # user or another tool
    for event in ("turn", "session"):
        r = run("rotate.py", event)
        assert r.returncode == 0 and r.stdout == ""
        assert text(sandbox) == CUSTOM
    assert "changed outside spinnolingo" in (sandbox["home"] / "spinnolingo.log").read_text()


def test_external_removal_is_respected_while_enabled(sandbox, pack):
    sandbox["settings"].write_text("{}", encoding="utf-8")
    run("cli.py", "setup")
    sandbox["settings"].write_text('{"model": "opus"}', encoding="utf-8")
    run("rotate.py", "turn")
    assert text(sandbox) == '{"model": "opus"}'


def test_disable_does_not_overwrite_external_change(sandbox, pack):
    sandbox["settings"].write_text('{"spinnerVerbs": {"mode": "append", "verbs": ["Old"]}}', encoding="utf-8")
    run("cli.py", "setup")
    sandbox["settings"].write_text(CUSTOM, encoding="utf-8")
    r = run("cli.py", "disable")
    assert text(sandbox) == CUSTOM
    assert "changed outside spinnolingo" in r.stdout
    assert r.returncode == 1


def test_setup_again_takes_over_and_backs_up_the_new_value(sandbox, pack):
    sandbox["settings"].write_text('{"spinnerVerbs": {"mode": "append", "verbs": ["Old"]}}', encoding="utf-8")
    run("cli.py", "setup")
    sandbox["settings"].write_text(CUSTOM, encoding="utf-8")
    assert run("cli.py", "setup").returncode == 0               # explicit: take over again
    assert spinner(sandbox)["mode"] == "replace"
    assert run("cli.py", "disable").returncode == 0
    assert text(sandbox) == CUSTOM                               # the newer value comes back


@pytest.mark.parametrize("backup", [None, "not json", '{"had_key": true}'])
def test_missing_or_corrupt_backup_is_reported(sandbox, pack, backup):
    sandbox["settings"].write_text('{"model": "opus"}', encoding="utf-8")
    run("cli.py", "setup")
    bp = sandbox["home"] / "backup.json"
    if backup is None:
        bp.unlink()
    else:
        bp.write_text(backup, encoding="utf-8")
    r = run("cli.py", "disable")
    assert r.returncode == 1
    assert "backup" in r.stdout.lower()
    # spinnolingo's own word is removed, so Claude Code's default spinner is back
    assert json.loads(text(sandbox)) == {"model": "opus"}


def test_disable_without_ever_writing_is_fine(sandbox, pack):
    sandbox["settings"].write_text('{"model": "opus"}', encoding="utf-8")
    r = run("cli.py", "disable")
    assert r.returncode == 0
    assert text(sandbox) == '{"model": "opus"}'


def test_failed_setup_does_not_stay_enabled(sandbox, pack):
    sandbox["settings"].write_text("{broken", encoding="utf-8")
    r = run("cli.py", "setup")
    assert r.returncode == 1
    assert config.load()["enabled"] is False
    assert text(sandbox) == "{broken"


def test_disable_waits_for_a_running_hook(sandbox, pack, monkeypatch):
    """A Stop hook that is mid-rotation must not write after disable restored."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import cli

    original = '{"model": "opus"}'
    sandbox["settings"].write_text(original, encoding="utf-8")
    assert cli.main(["setup"]) == 0
    real = scheduler.next_word
    started = threading.Event()

    def slow(*a, **kw):
        started.set()
        time.sleep(0.3)
        return real(*a, **kw)

    monkeypatch.setattr(scheduler, "next_word", slow)
    hook = threading.Thread(target=engine.rotate_now, args=("turn",))
    hook.start()
    started.wait(5)
    assert cli.main(["disable"]) == 0
    hook.join()
    assert text(sandbox) == original
