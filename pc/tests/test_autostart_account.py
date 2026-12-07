import json
import sys
from pathlib import Path

import pytest

from miniclaude import account, autostart, install_hooks, setup_actions

TEST_KEY = r"Software\MiniClaudeTest\Run"


@pytest.fixture
def key(tmp_path, monkeypatch):
    if sys.platform != "win32":
        # Linux: a "chave" é o arquivo .desktop
        path = tmp_path / "autostart" / "miniclaude.desktop"
        monkeypatch.setattr(autostart, "desktop_file", lambda: path)
        yield str(path)
        return
    import winreg
    yield TEST_KEY
    for k in (TEST_KEY, r"Software\MiniClaudeTest"):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, k)
        except OSError:
            pass


@pytest.mark.skipif(sys.platform != "win32", reason="registro do Windows")
def test_autostart_enable_disable(key):
    assert autostart.is_enabled(key=key) is False
    autostart.enable('"C:/A/MiniClaude.exe"', key=key)
    assert autostart.is_enabled(key=key) is True
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
        assert winreg.QueryValueEx(k, "MiniClaude")[0] == '"C:/A/MiniClaude.exe"'
    autostart.disable(key=key)
    assert autostart.is_enabled(key=key) is False


@pytest.mark.skipif(sys.platform == "win32", reason="arquivo .desktop do Linux")
def test_autostart_desktop_file(key):
    assert autostart.is_enabled(key=key) is False
    autostart.enable("/opt/mc/miniclaude tray", key=key)
    assert autostart.is_enabled(key=key) is True
    text = Path(key).read_text(encoding="utf-8")
    assert "Exec=/opt/mc/miniclaude tray" in text
    autostart.disable(key=key)
    assert autostart.is_enabled(key=key) is False


def test_autostart_disable_when_missing(key):
    autostart.disable(key=key)


def test_has_login(tmp_path):
    assert account.has_login(tmp_path) is False
    (tmp_path / ".credentials.json").write_text(json.dumps({"mcpOAuth": {}}))
    assert account.has_login(tmp_path) is False
    (tmp_path / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {"refreshToken": "r"}}))
    assert account.has_login(tmp_path) is True


def test_start_login_without_cli(tmp_path):
    calls = []
    prof = account.Profile("1", tmp_path, tmp_path / ".claude.json")
    assert account.start_login(prof, which=lambda n: None, popen=lambda *a, **k: calls.append(a)) is False
    assert calls == []


def test_start_login_runs_claude_auth_login(tmp_path):
    calls = []
    prof = account.Profile("1", tmp_path, tmp_path / ".claude.json")
    ok = account.start_login(prof, which=lambda n: "C:/npm/claude.cmd",
                             popen=lambda args, **k: calls.append((args, k)))
    assert ok is True
    assert calls[0][0][-3:] == ["C:/npm/claude.cmd", "auth", "login"]
    if sys.platform == "win32":
        assert "creationflags" in calls[0][1]


def test_install_and_uninstall_actions(tmp_path, monkeypatch, key):
    settings = tmp_path / "settings.json"
    monkeypatch.setattr(install_hooks, "SETTINGS", settings)
    monkeypatch.setattr(autostart, "RUN_KEY", key)
    assert setup_actions.install() == 0
    assert "Stop" in json.loads(settings.read_text(encoding="utf-8"))["hooks"]
    assert autostart.is_enabled(key=key)
    assert setup_actions.uninstall() == 0
    assert "hooks" not in json.loads(settings.read_text(encoding="utf-8"))
    assert not autostart.is_enabled(key=key)


def test_uninstall_with_broken_settings_still_removes_autostart(tmp_path, monkeypatch, key):
    settings = tmp_path / "settings.json"
    settings.write_text("{ quebrado", encoding="utf-8")
    monkeypatch.setattr(install_hooks, "SETTINGS", settings)
    monkeypatch.setattr(autostart, "RUN_KEY", key)
    autostart.enable('"x"', key=key)
    assert setup_actions.uninstall() == 1
    assert not autostart.is_enabled(key=key)


def test_install_with_broken_settings_still_enables_autostart(tmp_path, monkeypatch, key):
    settings = tmp_path / "settings.json"
    settings.write_text("{ quebrado", encoding="utf-8")
    monkeypatch.setattr(install_hooks, "SETTINGS", settings)
    monkeypatch.setattr(autostart, "RUN_KEY", key)
    assert setup_actions.install() == 1
    assert autostart.is_enabled(key=key)
