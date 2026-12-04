import io
import json
import os
import sys

from miniclaude import cli, install_hooks
from miniclaude.install_hooks import hook_command, merge_hooks


def test_hook_command_frozen_points_to_hook_exe():
    exe = os.path.join("C:/A", "MiniClaude.exe")
    assert hook_command(exe, frozen=True) == '"' + os.path.join("C:/A", "miniclaude-hook.exe") + '"'


def test_hook_command_dev_unchanged():
    assert hook_command("C:/py/python.exe") == '"C:/py/python.exe" -P -m miniclaude.hook'


def test_exe_hooks_replace_dev_hooks():
    dev = merge_hooks({}, '"C:/py/python.exe" -P -m miniclaude.hook')
    new_cmd = '"C:/A/miniclaude-hook.exe"'
    out = merge_hooks(dev, new_cmd)
    for ev in install_hooks.EVENTS:
        assert [h["command"] for e in out["hooks"][ev] for h in e["hooks"]] == [new_cmd]


def test_cli_install_hooks(tmp_path, monkeypatch):
    p = tmp_path / "settings.json"
    monkeypatch.setattr(install_hooks, "SETTINGS", p)
    assert cli.main(["install-hooks"]) == 0
    assert "Stop" in json.loads(p.read_text(encoding="utf-8"))["hooks"]
    assert cli.main(["install-hooks", "--uninstall"]) == 0
    assert "hooks" not in json.loads(p.read_text(encoding="utf-8"))


def test_cli_hook_with_empty_stdin_returns_zero(monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"")))
    assert cli.main(["hook"]) == 0
