import json
import os
import subprocess
import sys

import pytest

from spinnolingo import paths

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


def spinner(sandbox):
    return json.loads(sandbox["settings"].read_text(encoding="utf-8")).get("spinnerVerbs")


def test_hook_is_silent_and_noop_until_setup(sandbox, pack):
    sandbox["settings"].write_text('{"model": "opus"}', encoding="utf-8")
    r = run("rotate.py", "prompt")
    assert r.returncode == 0 and r.stdout == "" and r.stderr == ""
    assert sandbox["settings"].read_text(encoding="utf-8") == '{"model": "opus"}'


def test_full_lifecycle(sandbox, pack):
    original = '{\n  "model": "opus",\n  "spinnerVerbs": {"mode": "append", "verbs": ["Mine"]}\n}\n'
    sandbox["settings"].write_text(original, encoding="utf-8")

    r = run("cli.py", "setup", "--pack", "en-es")
    assert r.returncode == 0, r.stdout + r.stderr
    sv = spinner(sandbox)
    assert sv == {"mode": "replace", "verbs": ["palabra0 (word0)"]}  # one new word, translated

    before = sv["verbs"]
    r = run("rotate.py", "prompt")
    assert r.returncode == 0 and r.stdout == ""
    assert spinner(sandbox)["verbs"] != before

    r = run("cli.py", "stats")
    assert r.returncode == 0 and "Words seen" in r.stdout

    r = run("cli.py", "disable")
    assert r.returncode == 0, r.stdout
    assert sandbox["settings"].read_text(encoding="utf-8") == original

    # after disable, hooks do nothing
    run("rotate.py", "prompt")
    assert sandbox["settings"].read_text(encoding="utf-8") == original


def test_session_start_keeps_a_waiting_word(sandbox, pack):
    sandbox["settings"].write_text("{}", encoding="utf-8")
    run("cli.py", "setup")
    first = spinner(sandbox)["verbs"]
    run("rotate.py", "session")  # not shown yet: keep it
    assert spinner(sandbox)["verbs"] == first
    run("rotate.py", "prompt")
    second = spinner(sandbox)["verbs"]
    assert second != first
    # if something else replaced the spinner, session start writes a word again
    sandbox["settings"].write_text('{"spinnerVerbs": {"mode": "append", "verbs": ["x"]}}', encoding="utf-8")
    run("rotate.py", "session")
    assert spinner(sandbox)["mode"] == "replace"


def test_level_skips_frequent_words(sandbox, pack):
    sandbox["settings"].write_text("{}", encoding="utf-8")
    r = run("cli.py", "setup", "--start-rank", "50")
    assert r.returncode == 0, r.stdout
    assert spinner(sandbox)["verbs"] == ["palabra49 (word49)"]
    assert "treated as known" in run("cli.py", "stats").stdout


def test_setup_creates_missing_settings(sandbox, pack):
    r = run("cli.py", "setup")
    assert r.returncode == 0, r.stdout
    assert spinner(sandbox)["verbs"]


def test_hook_survives_corrupt_settings_and_state(sandbox, pack):
    sandbox["settings"].write_text("{}", encoding="utf-8")
    run("cli.py", "setup")
    sandbox["settings"].write_text("{broken", encoding="utf-8")
    (sandbox["home"] / "state.json").write_text("garbage", encoding="utf-8")
    r = run("rotate.py", "prompt")
    assert r.returncode == 0 and r.stdout == "" and r.stderr == ""
    assert sandbox["settings"].read_text(encoding="utf-8") == "{broken"
    assert "skip" in (sandbox["home"] / "spinnolingo.log").read_text(encoding="utf-8")


def test_hook_survives_missing_pack(sandbox, pack):
    sandbox["settings"].write_text("{}", encoding="utf-8")
    run("cli.py", "setup")
    cfg = json.loads((sandbox["home"] / "config.json").read_text())
    cfg["pack"] = "xx-yy"
    (sandbox["home"] / "config.json").write_text(json.dumps(cfg))
    r = run("rotate.py", "prompt")
    assert r.returncode == 0 and r.stdout == ""


def test_switch_unknown_pack(sandbox, pack):
    r = run("cli.py", "switch", "xx-yy")
    assert r.returncode == 1 and "Unknown pack" in r.stdout


def test_setup_rejects_bad_values(sandbox, pack):
    r = run("cli.py", "setup", "--new-per-day", "5000")
    assert r.returncode == 1 and "between" in r.stdout



def test_parallel_rotations_do_not_lose_progress(sandbox, pack, monkeypatch):
    """Two sessions rotating at once must not overwrite each other's state.

    Threads stand in for sessions (flock locks are per open file, so they
    exclude each other just like processes). A sleep inside the scheduler
    widens the race window so the test fails reliably without the lock.
    """
    import threading
    import time

    from spinnolingo import config, engine, scheduler

    sandbox["settings"].write_text("{}", encoding="utf-8")
    cfg = dict(config.DEFAULTS, enabled=True, new_per_day=1000)
    config.save(cfg)
    real = scheduler.next_word

    def slow_rotate(*a, **kw):
        words = real(*a, **kw)
        time.sleep(0.05)
        return words

    monkeypatch.setattr(scheduler, "next_word", slow_rotate)
    threads = [threading.Thread(target=engine.rotate_now, args=("prompt",)) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    pstate = json.loads((sandbox["home"] / "state.json").read_text())["packs"]["en-es"]
    # every rotation shows one word; a lost update would drop exposures
    assert sum(card[2] for card in pstate["cards"].values()) == 6
