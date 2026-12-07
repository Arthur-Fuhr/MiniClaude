import json
from pathlib import Path

import miniclaude
from miniclaude import updater as up
from miniclaude.daemon import Daemon

REL = {"tag_name": "v9.9.0", "assets": [
    {"name": "miniclaude-firmware.bin", "browser_download_url": "https://x/fw.bin"},
    {"name": "MiniClaude-linux.tar.gz", "browser_download_url": "https://x/linux.tgz"},
    {"name": "MiniClaude-Setup.exe", "browser_download_url": "https://x/setup.exe"}]}


def test_version_file_matches_package():
    root = Path(__file__).resolve().parents[2]
    assert (root / "VERSION").read_text().strip() == miniclaude.__version__


def test_parse_and_compare_versions():
    assert up.parse_version("v0.5.0") == (0, 5, 0)
    assert up.parse_version("0.3") == (0, 3, 0)
    assert up.parse_version("dev") is None
    assert up.is_newer("v0.5.0", "0.3")
    assert up.is_newer("0.5.0", "dev")          # firmware sem versão: atualiza
    assert not up.is_newer("v0.5.0", "0.5.0")
    assert not up.is_newer("lixo", "0.1")


def make(clock=lambda: 0.0, **kw):
    calls = []
    u = up.Updater(get_json=lambda url: calls.append(url) or REL,
                   download=lambda url, dest: dest, clock=clock, **kw)
    return u, calls


def test_latest_is_cached_for_6h():
    t = [0.0]
    u, calls = make(clock=lambda: t[0])
    assert u.latest().version == "v9.9.0"
    u.latest()
    assert len(calls) == 1
    t[0] = up.CHECK_EVERY_S + 1
    u.latest()
    assert len(calls) == 2


def test_firmware_needed():
    u, _ = make()
    assert u.firmware_needed("0.3") == "https://x/fw.bin"
    assert u.firmware_needed(None) == "https://x/fw.bin"       # não respondeu
    assert u.firmware_needed("9.9.0") is None


def test_check_pc_runs_installer_when_installed(monkeypatch):
    ran = []
    u, _ = make(pc_installer=ran.append)
    monkeypatch.setattr(up, "can_update_pc", lambda: True)
    monkeypatch.setattr(up.sys, "platform", "linux")
    assert u.check_pc() is True
    assert ran[0].name == "MiniClaude-linux.tar.gz"


def test_check_pc_dev_mode_only_reports(monkeypatch):
    ran = []
    u, _ = make(pc_installer=ran.append)
    monkeypatch.setattr(up, "can_update_pc", lambda: False)
    assert u.check_pc() is False and ran == []
    assert "9.9.0" in u.status


def test_update_firmware_releases_and_reopens_port():
    order = []
    u, _ = make(flasher=lambda port, path: order.append(("flash", port, path.name)))
    ok = u.update_firmware("/dev/ttyACM0", "https://x/fw.bin",
                           lambda: order.append("pause"), lambda: order.append("resume"))
    assert ok
    assert order == ["pause", ("flash", "/dev/ttyACM0", "miniclaude-firmware.bin"), "resume"]
    assert u.busy is False


class FakeLink:
    def __init__(self):
        self.sent, self.lines, self.just, self.port, self.connected = [], [], True, "/dev/ttyX", True

    def take_just_connected(self):
        j, self.just = self.just, False
        return j

    def read_lines(self):
        out, self.lines = self.lines, []
        return out

    def send(self, data):
        self.sent.append(data)
        return True


def test_daemon_pings_and_flashes_when_no_hello(monkeypatch):
    started = []

    class FakeUpdater:
        busy = False

        def firmware_needed(self, fw):
            started.append(fw)
            return None

    link = FakeLink()
    d = Daemon(link, tally=None, token_getter=lambda: None, fetch=None)
    d.updater = FakeUpdater()
    monkeypatch.setattr(d, "tick", d.tick)
    d._check_firmware(0.0, True)
    assert link.sent == [b'{"t":"ping"}\n']
    d._check_firmware(1.0, False)              # ainda esperando o hello
    d._check_firmware(up.HELLO_WAIT_S + 1, False)
    import time
    for _ in range(50):
        if started:
            break
        time.sleep(0.01)
    assert started == [None]                   # ninguém respondeu: pergunta com fw None
