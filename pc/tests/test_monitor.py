import json

from miniclaude import plugins
from miniclaude.config import DEFAULTS
from miniclaude.daemon import Daemon
from miniclaude.plugins import PluginHost
from miniclaude.plugins import monitor as mon

from test_daemon import FakeLink, FakeTally


def new_cfg():
    c = dict(DEFAULTS)
    c["plugins"] = []
    return c


# ---------- leitura ----------

LHM = {"Text": "Sensor", "Children": [{"Text": "DESKTOP", "Children": [
    {"Text": "ASUS TUF", "Children": []},
    {"Text": "Intel Core i7-10700F", "ImageURL": "images_icon/cpu.png", "Children": [
        {"Text": "Clocks", "Children": [{"Text": "CPU Core #1", "Value": "4700 MHz"}]},
        {"Text": "Temperatures", "Children": [
            {"Text": "CPU Core #1", "Value": "51,0 °C"},
            {"Text": "CPU Package", "Value": "63,5 °C"},
        ]},
    ]},
    {"Text": "NVIDIA GeForce RTX 3060", "ImageURL": "images_icon/nvidia.png", "Children": [
        {"Text": "Temperatures", "Children": [{"Text": "GPU Core", "Value": "60.0 °C"}]},
    ]},
]}]}


def test_lhm_cpu_temp_reads_package():
    assert mon.lhm_cpu_temp(LHM) == 64  # arredonda, vírgula ou ponto


def test_lhm_cpu_temp_falls_back_to_hottest_core_or_amd_tctl():
    amd = {"Children": [{"Text": "AMD Ryzen 7", "ImageURL": "images_icon/cpu.png", "Children": [
        {"Text": "Temperatures", "Children": [{"Text": "Core (Tctl/Tdie)", "Value": "71.2 °C"}]}]}]}
    assert mon.lhm_cpu_temp(amd) == 71
    cores = {"Children": [{"Text": "Intel", "ImageURL": "images_icon/cpu.png", "Children": [
        {"Text": "Temperatures", "Children": [{"Text": "CPU Core #1", "Value": "50 °C"},
                                              {"Text": "CPU Core #2", "Value": "58 °C"}]}]}]}
    assert mon.lhm_cpu_temp(cores) == 58


def test_lhm_cpu_temp_none_without_cpu():
    assert mon.lhm_cpu_temp({"Children": []}) is None
    assert mon.lhm_cpu_temp({"Children": [{"Text": "x", "ImageURL": "images_icon/cpu.png",
                                           "Children": [{"Text": "Load", "Value": "3 %"}]}]}) is None


def test_gpu_short_name():
    assert mon.short_gpu_name("NVIDIA GeForce RTX 3060") == "RTX 3060"
    assert mon.short_gpu_name("AMD Radeon RX 7800 XT") == "RX 7800 XT"
    assert len(mon.short_gpu_name("NVIDIA GeForce RTX 4090 Laptop GPU With A Long Name")) <= 14


class FakePsutil:
    def __init__(self):
        self.calls = 0

    def cpu_percent(self, interval=None):
        self.calls += 1
        return 34.6

    def virtual_memory(self):
        class M:
            percent = 81.8
            used = 26_741 * 2**20
            total = 32 * 2**30
        return M()


def test_read_cpu_ram():
    assert mon.read_cpu_ram(FakePsutil()) == {"c": 35, "r": 82, "ru": 261, "rt": 32}


class FakeGpu:
    def __init__(self, vals):
        self.vals = vals

    def read(self):
        return dict(self.vals)


def make_monitor(gpu=None, cpu_temp=None):
    return mon.Monitor(psutil_mod=FakePsutil(),
                       gpu=FakeGpu(gpu if gpu is not None else
                                   {"g": 39, "gt": 61, "vu": 5371, "vt": 12288, "gp": 67,
                                    "gc": 1957, "gf": 0, "gn": "RTX 3060"}),
                       cpu_temp=lambda: cpu_temp)


def test_sample_joins_everything():
    s = make_monitor(cpu_temp=55).sample()
    assert s == {"c": 35, "r": 82, "ru": 261, "rt": 32, "ct": 55, "g": 39, "gt": 61, "vu": 5371,
                 "vt": 12288, "gp": 67, "gc": 1957, "gf": 0, "gn": "RTX 3060"}


def test_sample_leaves_out_what_it_cannot_read():
    s = make_monitor(gpu={}, cpu_temp=None).sample()
    assert s == {"c": 35, "r": 82, "ru": 261, "rt": 32}


def test_monitor_message_is_one_short_line():
    m = mon.monitor_msg(make_monitor(cpu_temp=55).sample())
    assert m.endswith(b"\n") and m.count(b"\n") == 1 and len(m) < 200
    assert json.loads(m)["t"] == "mon"


# ---------- só manda com o app aberto no aparelho ----------

def test_sends_only_while_device_watches():
    m = make_monitor()
    assert m.step(0.0) is None                      # app fechado: nada
    m.on_device({"t": "mon", "on": 1}, 1.0)
    out = m.step(1.0)
    assert out is not None and json.loads(out)["c"] == 35
    assert m.step(1.5) is None                      # uma vez por segundo
    assert m.step(2.0) is not None
    m.on_device({"t": "mon", "on": 0}, 2.5)
    assert m.step(3.0) is None                      # saiu do app


def test_watch_expires_without_keepalive():
    m = make_monitor()
    m.on_device({"t": "mon", "on": 1}, 0.0)
    assert m.step(0.0) is not None
    assert m.step(mon.WATCH_S - 1) is not None
    assert m.step(mon.WATCH_S + 1) is None          # aparelho sumiu / reiniciou


def test_ignores_other_device_messages():
    m = make_monitor()
    m.on_device({"t": "media", "a": "next"}, 0.0)
    assert m.step(0.0) is None


# ---------- plugin ----------

def test_monitor_plugin_install_and_status():
    cfg = new_cfg()
    assert plugins.find("monitor").optional
    plugins.install(cfg, "monitor")
    assert plugins.enabled_ids(cfg) == ["monitor"]
    ok, text = plugins.status(cfg, "monitor")
    assert ok and text
    plugins.uninstall(cfg, "monitor")
    assert plugins.enabled_ids(cfg) == []


def test_host_sends_monitor_when_device_opens_app():
    cfg = new_cfg()
    plugins.install(cfg, "monitor")
    host = PluginHost(cfg, clock=lambda: 1.0, gsi_port=0, monitor_factory=make_monitor)
    host.apply()
    try:
        d = Daemon(FakeLink(), FakeTally(), lambda: None, lambda t: None)
        d.plugins = host
        d.tick(0.0)
        assert {"t": "apps", "on": ["monitor"]} in d.link.sent
        assert not [x for x in d.link.sent if x["t"] == "mon"]
        d.link.incoming.append(b'{"t":"mon","on":1}\n')
        d.tick(1.0)
        host.monitor_step(1.0)  # a thread do monitor faz isso sozinha a cada segundo
        d.pump_plugins(1.0)
        got = [x for x in d.link.sent if x["t"] == "mon"]
        assert got and got[0]["gn"] == "RTX 3060"
        plugins.uninstall(cfg, "monitor")
        host.apply()
        assert host._monitor is None
    finally:
        host.stop()


def test_sensors_cpu_temp_intel_amd_and_fallback():
    from types import SimpleNamespace as S
    intel = {"coretemp": [S(label="Core 0", current=50.0), S(label="Package id 0", current=58.4)]}
    assert mon.sensors_cpu_temp(intel) == 58
    amd = {"k10temp": [S(label="Tccd1", current=60.0), S(label="Tctl", current=66.6)]}
    assert mon.sensors_cpu_temp(amd) == 67
    other = {"acpitz": [S(label="", current=41.0), S(label="", current=45.0)]}
    assert mon.sensors_cpu_temp(other) == 45
    assert mon.sensors_cpu_temp({"nvme": [S(label="Composite", current=40.0)]}) is None
