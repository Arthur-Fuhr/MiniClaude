import sys

import pytest

from miniclaude import paths
from miniclaude.config import load_config, save_config


def test_app_dir_respects_env_and_is_created(tmp_path, monkeypatch):
    home = tmp_path / "mc"
    monkeypatch.setenv("MINICLAUDE_HOME", str(home))
    assert paths.app_dir() == home
    assert home.is_dir()
    assert paths.config_path() == home / "config.toml"
    assert paths.log_path() == home / "miniclaude.log"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows")
def test_app_dir_defaults_to_appdata(tmp_path, monkeypatch):
    monkeypatch.delenv("MINICLAUDE_HOME", raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert paths.app_dir() == tmp_path / "MiniClaude"


@pytest.mark.skipif(sys.platform == "win32", reason="Linux")
def test_app_dir_defaults_to_xdg_config(tmp_path, monkeypatch):
    monkeypatch.delenv("MINICLAUDE_HOME", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert paths.app_dir() == tmp_path / "MiniClaude"


def test_config_roundtrip_with_account_asked(tmp_path):
    p = tmp_path / "config.toml"
    assert load_config(p) == {"port": "", "account_connected": False, "account_asked": False,
                              "active_account": "1", "plugins": [], "cs2_token": "", "cs2_dir": "",
                              "discord_client_id": "", "discord_client_secret": "",
                              "teams_client_id": "", "teams_tenant": "",
                              "ha_url": "", "ha_token": "", "ha_entities": "",
                              "ha_claude_light": ""}
    save_config(p, {"port": "COM8", "account_connected": True, "account_asked": True,
                    "active_account": "2"})
    assert load_config(p) == {"port": "COM8", "account_connected": True, "account_asked": True,
                              "active_account": "2", "plugins": [], "cs2_token": "", "cs2_dir": "",
                              "discord_client_id": "", "discord_client_secret": "",
                              "teams_client_id": "", "teams_tenant": "",
                              "ha_url": "", "ha_token": "", "ha_entities": "",
                              "ha_claude_light": ""}


def test_config_roundtrip_plugins(tmp_path):
    p = tmp_path / "config.toml"
    save_config(p, {"plugins": ["cs2", "x y"], "cs2_token": "abc",
                    "cs2_dir": r"C:\Jogos\cfg"})
    cfg = load_config(p)
    assert cfg["plugins"] == ["cs2"]
    assert cfg["cs2_token"] == "abc"
    assert cfg["cs2_dir"] == r"C:\Jogos\cfg"


def test_old_config_without_account_asked(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text('port = ""\naccount_connected = true\n', encoding="utf-8")
    assert load_config(p)["account_asked"] is False


def test_default_path_uses_app_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("MINICLAUDE_HOME", str(tmp_path))
    save_config(None, {"port": "COM1", "account_connected": False, "account_asked": True})
    assert (tmp_path / "config.toml").exists()
    assert load_config()["port"] == "COM1"
