import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    """Point every path at a temp folder so tests never touch real settings."""
    settings = tmp_path / "settings.json"
    home = tmp_path / "spinnolingo-home"
    monkeypatch.setenv("SPINNOLINGO_SETTINGS_PATH", str(settings))
    monkeypatch.setenv("SPINNOLINGO_HOME", str(home))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    return {"settings": settings, "home": home, "tmp": tmp_path}
