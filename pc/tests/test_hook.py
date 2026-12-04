import copy
import json
import subprocess
import sys
import time

from miniclaude.install_hooks import EVENTS, install, merge_hooks, unmerge_hooks

CMD = "py -m miniclaude.hook"


def run_hook(stdin: bytes):
    t = time.monotonic()
    r = subprocess.run([sys.executable, "-m", "miniclaude.hook"], input=stdin, capture_output=True)
    return r, time.monotonic() - t


def test_hook_exits_zero_fast_when_daemon_down():
    r, dt = run_hook(b'{"hook_event_name":"Stop"}')
    assert r.returncode == 0 and dt < 2.0
    assert r.stdout == b""


def test_hook_exits_zero_on_garbage_stdin():
    r, _ = run_hook(b"\xff\x00garbage")
    assert r.returncode == 0


def test_hook_delivers_to_server():
    from miniclaude.hook_server import start_hook_server
    got = []
    srv = start_hook_server(got.append, port=0)
    port = srv.server_address[1]
    r = subprocess.run([sys.executable, "-m", "miniclaude.hook", "--port", str(port)],
                       input=b'{"hook_event_name":"Stop","session_id":"x"}')
    srv.shutdown()
    assert r.returncode == 0
    assert got == [{"hook_event_name": "Stop", "session_id": "x"}]


def test_merge_preserves_existing_and_is_idempotent():
    s = {"enabledPlugins": {"x": True},
         "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "other"}]}]}}
    once = merge_hooks(copy.deepcopy(s), CMD)
    twice = merge_hooks(copy.deepcopy(once), CMD)
    assert once == twice and once["enabledPlugins"] == {"x": True}
    assert len(once["hooks"]["Stop"]) == 2
    for ev in EVENTS:
        assert any("miniclaude.hook" in h["command"] for e in once["hooks"][ev] for h in e["hooks"])


def test_merge_replaces_old_command():
    once = merge_hooks({}, "old -m miniclaude.hook")
    again = merge_hooks(once, CMD)
    cmds = [h["command"] for e in again["hooks"]["Stop"] for h in e["hooks"]]
    assert cmds == [CMD]


def test_uninstall_removes_only_ours():
    s = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "other"}]}]}}
    out = unmerge_hooks(merge_hooks(copy.deepcopy(s), CMD))
    assert out == s


def test_install_creates_backup_and_file(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text(json.dumps({"a": 1}), encoding="utf-8")
    install(p, CMD)
    assert json.loads(p.read_text(encoding="utf-8"))["a"] == 1
    assert len(list(tmp_path.glob("settings.json.bak-*"))) == 1


def test_install_when_settings_missing(tmp_path):
    p = tmp_path / "settings.json"
    install(p, CMD)
    assert "Stop" in json.loads(p.read_text(encoding="utf-8"))["hooks"]


def test_hook_fast_when_daemon_down():
    best = min(run_hook(b'{"hook_event_name":"Stop"}')[1] for _ in range(3))
    assert best < 0.5  # limite do plano: < 0,5 s (0,35 dava falso negativo com a máquina ocupada)


def test_installed_command_isolates_import_path():
    from miniclaude.install_hooks import hook_command
    assert hook_command("C:/py/python.exe") == '"C:/py/python.exe" -P -m miniclaude.hook'
