import json

import pytest

from miniclaude import cli, plugins, setup_actions
from miniclaude.config import DEFAULTS, load_config
from miniclaude.daemon import Daemon
from miniclaude.plugins import PluginHost, PluginError, cs2_paths
from miniclaude.plugins.cs2_paths import CFG_NAME

from test_daemon import FakeLink, FakeTally


def new_cfg():
    c = dict(DEFAULTS)
    c["plugins"] = []
    return c


@pytest.fixture
def game(tmp_path, monkeypatch):
    d = tmp_path / "cfg"
    d.mkdir()
    monkeypatch.setattr(cs2_paths, "find_cfg_dir", lambda steam=None: d)
    return d


@pytest.fixture
def no_game(monkeypatch):
    monkeypatch.setattr(cs2_paths, "find_cfg_dir", lambda steam=None: None)


def test_install_cs2_writes_cfg_and_enables(game):
    cfg = new_cfg()
    plugins.install(cfg, "cs2")
    assert plugins.enabled_ids(cfg) == ["cs2"]
    assert cfg["cs2_token"]
    assert cfg["cs2_token"] in (game / CFG_NAME).read_text()
    assert plugins.status(cfg, "cs2")[0] is True
    assert "Instalado" in plugins.status(cfg, "cs2")[1]


def test_uninstall_cs2_removes_only_ours(game):
    cfg = new_cfg()
    (game / "gamestate_integration_logitech.cfg").write_text("x")
    plugins.install(cfg, "cs2")
    plugins.uninstall(cfg, "cs2")
    assert plugins.enabled_ids(cfg) == []
    assert not (game / CFG_NAME).exists()
    assert (game / "gamestate_integration_logitech.cfg").exists()


def test_install_without_game_stays_enabled_and_explains(no_game):
    cfg = new_cfg()
    with pytest.raises(PluginError):
        plugins.install(cfg, "cs2")
    assert plugins.enabled_ids(cfg) == ["cs2"]
    assert "não foi encontrado" in plugins.status(cfg, "cs2")[1]


def test_install_with_chosen_folder(tmp_path, no_game):
    cfg = new_cfg()
    d = tmp_path / "escolhida"
    d.mkdir()
    plugins.install(cfg, "cs2", cfg_dir=d)
    assert (d / CFG_NAME).exists()
    assert cfg["cs2_dir"] == str(d)


def test_heal_puts_file_back(game):
    cfg = new_cfg()
    plugins.install(cfg, "cs2")
    (game / CFG_NAME).unlink()
    assert "sumiu" in plugins.status(cfg, "cs2")[1]
    assert plugins.heal(cfg) is True
    assert (game / CFG_NAME).exists()
    assert plugins.heal(cfg) is False


def test_claude_cannot_be_removed():
    cfg = new_cfg()
    plugins.uninstall(cfg, "claude")
    assert plugins.is_installed(cfg, "claude")


def test_cli_plugin_install(tmp_path, monkeypatch, game):
    monkeypatch.setenv("MINICLAUDE_HOME", str(tmp_path / "home"))
    assert cli.main(["plugin", "install", "cs2"]) == 0
    assert load_config()["plugins"] == ["cs2"]
    assert cli.main(["plugin", "list"]) == 0
    assert cli.main(["plugin", "install", "nada"]) == 2


def test_cli_plugin_install_without_game_returns_1_but_saves(tmp_path, monkeypatch, no_game):
    monkeypatch.setenv("MINICLAUDE_HOME", str(tmp_path / "home"))
    assert cli.main(["plugin", "install", "cs2"]) == 1
    assert load_config()["plugins"] == ["cs2"]


def test_uninstall_miniclaude_removes_plugin_files(tmp_path, monkeypatch, game):
    monkeypatch.setenv("MINICLAUDE_HOME", str(tmp_path / "home"))
    assert cli.main(["plugin", "install", "cs2"]) == 0
    setup_actions.remove_plugins()
    assert not (game / CFG_NAME).exists()


def _daemon(host):
    d = Daemon(FakeLink(), FakeTally(), lambda: None, lambda t: None)
    d.plugins = host
    return d


def test_daemon_sends_apps_on_replay():
    cfg = new_cfg()
    cfg["plugins"] = ["cs2"]
    host = PluginHost(cfg, gsi_port=0)
    d = _daemon(host)
    d.tick(0.0)
    assert {"t": "apps", "on": ["cs2"]} in d.link.sent


def test_host_forwards_cs2_changes(game):
    cfg = new_cfg()
    plugins.install(cfg, "cs2")
    t = [100.0]
    host = PluginHost(cfg, clock=lambda: t[0], gsi_port=0)
    host.apply()
    try:
        assert host.messages(t[0], heartbeat=True) == []  # jogo ainda não mandou nada
        host._cs2_state.update({"provider": {"steamid": "1"}, "round": {"phase": "live"},
                                "player": {"steamid": "1", "state": {"health": 50}}}, t[0])
        out = [json.loads(m) for m in host.messages(t[0], heartbeat=False)]
        assert out and out[0]["t"] == "cs2" and out[0]["hp"] == 50
        assert host.messages(t[0], heartbeat=False) == []  # nada mudou
        plugins.uninstall(cfg, "cs2")
        host.apply()
        assert host._cs2_state is None
    finally:
        host.stop()


def test_heal_updates_old_cfg(game):
    cfg = new_cfg()
    plugins.install(cfg, "cs2")
    (game / CFG_NAME).write_text("versao velha")
    assert plugins.heal(cfg) is True
    assert '"phase_countdowns" "1"' in (game / CFG_NAME).read_text()


def test_daemon_pump_sends_cs2_right_away(game):
    cfg = new_cfg()
    plugins.install(cfg, "cs2")
    host = PluginHost(cfg, clock=lambda: 5.0, gsi_port=0)
    host.apply()
    try:
        d = _daemon(host)
        host._cs2_state.update({"provider": {"steamid": "1"}, "round": {"phase": "live", "bomb": "planted"},
                                "player": {"steamid": "1", "state": {"health": 50}}}, 5.0)
        d.pump_plugins(5.0)
        assert [m for m in d.link.sent if m["t"] == "cs2"][0]["b"] == "p"
    finally:
        host.stop()
