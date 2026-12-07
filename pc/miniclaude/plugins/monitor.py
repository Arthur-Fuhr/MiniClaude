"""Plugin "Monitor do PC": uso de CPU, RAM e GPU e temperaturas pro app Monitor do aparelho.

De onde vem cada número (tudo sem administrador):
  - CPU e RAM: psutil.
  - GPU NVIDIA: NVML (nvidia-ml-py), a mesma biblioteca do nvidia-smi: uso, temperatura,
    VRAM, consumo, clock e ventoinha. AMD/Intel: ainda não (ficam "--" no aparelho).
  - Temperatura da CPU: o Windows não dá sem administrador (a "zona térmica" do WMI é um
    número fixo da placa-mãe, não a CPU). Se o LibreHardwareMonitor estiver aberto com o
    servidor web ligado (Options → Remote Web Server, porta 8085), ela vem de lá.
    No Linux vem dos sensores do kernel (coretemp / k10temp), pelo psutil.
  - FPS: não. Só existe por jogo (PresentMon/RTSS) e o CS2 não manda pela integração.

Só manda com o app aberto no aparelho: ele avisa {"t":"mon","on":1} ao abrir e a cada
poucos segundos, e {"t":"mon","on":0} ao sair. Aberto, uma mensagem curta por segundo.
"""
from __future__ import annotations

import json
import logging
import sys
import threading
import time
import urllib.request

from ..protocol import _encode

log = logging.getLogger(__name__)

WATCH_S = 15          # sem aviso do aparelho há isso: app fechado (ou aparelho desligou)
PERIOD_S = 1.0
LHM_URL = "http://127.0.0.1:8085/data.json"
LHM_RETRY_S = 30
GPU_NAME_MAX = 14


def monitor_msg(sample: dict) -> bytes:
    return _encode({"t": "mon", **sample})


# ---------- leitura ----------

def read_cpu_ram(ps) -> dict:
    vm = ps.virtual_memory()
    return {"c": round(ps.cpu_percent(interval=None)), "r": round(vm.percent),
            "ru": round(vm.used / 2**30 * 10), "rt": round(vm.total / 2**30)}


def short_gpu_name(name: str) -> str:
    for prefix in ("NVIDIA GeForce ", "NVIDIA ", "AMD Radeon ", "AMD ", "Intel(R) ", "Intel "):
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    return name.strip()[:GPU_NAME_MAX].strip()


def _celsius(value: str) -> float | None:
    try:
        return float(value.split("°")[0].strip().replace(",", "."))
    except (ValueError, AttributeError):
        return None


def lhm_cpu_temp(data: dict) -> int | None:
    """Temperatura da CPU no data.json do LibreHardwareMonitor: "CPU Package" (Intel),
    "Core (Tctl/Tdie)" (AMD) ou o núcleo mais quente."""
    cpus = []

    def walk(node):
        if "cpu.png" in str(node.get("ImageURL", "")):
            cpus.append(node)
            return
        for ch in node.get("Children", []) or []:
            walk(ch)

    walk(data)
    for cpu in cpus:
        temps = []
        for group in cpu.get("Children", []) or []:
            if group.get("Text") != "Temperatures":
                continue
            for s in group.get("Children", []) or []:
                v = _celsius(s.get("Value", ""))
                if v is not None:
                    temps.append((s.get("Text", ""), v))
        for want in ("CPU Package", "Core (Tctl/Tdie)", "Core (Tctl)", "Core (Tdie)"):
            for name, v in temps:
                if name == want:
                    return round(v)
        cores = [v for name, v in temps if name.startswith(("CPU Core", "Core"))]
        if cores:
            return round(max(cores))
    return None


class LhmCpuTemp:
    """Lê o servidor web do LibreHardwareMonitor. Se não está aberto, tenta de novo a cada 30 s."""

    def __init__(self, url: str = LHM_URL, clock=time.monotonic):
        self.url = url
        self.clock = clock
        self._retry_at = 0.0

    def __call__(self) -> int | None:
        if self.clock() < self._retry_at:
            return None
        try:
            with urllib.request.urlopen(self.url, timeout=0.5) as r:
                return lhm_cpu_temp(json.loads(r.read().decode("utf-8")))
        except Exception:
            self._retry_at = self.clock() + LHM_RETRY_S
            return None


def sensors_cpu_temp(temps: dict) -> int | None:
    """Temperatura da CPU no psutil.sensors_temperatures() do Linux: "Package id 0" (Intel,
    coretemp), "Tctl"/"Tdie" (AMD, k10temp) ou o núcleo mais quente."""
    for chip, want in (("coretemp", ("Package id 0",)), ("k10temp", ("Tctl", "Tdie")),
                       ("zenpower", ("Tctl", "Tdie"))):
        for s in temps.get(chip, []):
            if s.label in want:
                return round(s.current)
    for chip in ("coretemp", "k10temp", "zenpower", "cpu_thermal", "acpitz"):
        vals = [s.current for s in temps.get(chip, []) if s.current]
        if vals:
            return round(max(vals))
    return None


class SensorsCpuTemp:
    """Linux: sensores do kernel (hwmon) pelo psutil. Sem sensor: None."""

    def __init__(self, psutil_mod=None):
        if psutil_mod is None:
            import psutil as psutil_mod
        self.ps = psutil_mod

    def __call__(self) -> int | None:
        try:
            return sensors_cpu_temp(self.ps.sensors_temperatures())
        except Exception:
            return None


class NvidiaGpu:
    """GPU NVIDIA pelo NVML (vem com o driver). Sem NVIDIA: devolve {} sempre."""

    def __init__(self):
        self._h = None
        self._name = ""
        self._failed = False

    def _init(self) -> bool:
        if self._h is not None:
            return True
        if self._failed:
            return False
        try:
            import pynvml
            pynvml.nvmlInit()
            self._h = pynvml.nvmlDeviceGetHandleByIndex(0)
            name = pynvml.nvmlDeviceGetName(self._h)
            self._name = short_gpu_name(name.decode() if isinstance(name, bytes) else name)
            return True
        except Exception:
            log.info("Monitor: sem GPU NVIDIA (NVML não abriu)")
            self._failed = True
            return False

    def read(self) -> dict:
        if not self._init():
            return {}
        import pynvml
        h = self._h
        out = {}
        reads = (
            ("g", lambda: pynvml.nvmlDeviceGetUtilizationRates(h).gpu),
            ("gt", lambda: pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU)),
            ("vu", lambda: pynvml.nvmlDeviceGetMemoryInfo(h).used >> 20),
            ("vt", lambda: pynvml.nvmlDeviceGetMemoryInfo(h).total >> 20),
            ("gp", lambda: round(pynvml.nvmlDeviceGetPowerUsage(h) / 1000)),
            ("gc", lambda: pynvml.nvmlDeviceGetClockInfo(h, pynvml.NVML_CLOCK_GRAPHICS)),
            ("gf", lambda: pynvml.nvmlDeviceGetFanSpeed(h)),
        )
        for key, fn in reads:
            try:
                out[key] = int(fn())
            except Exception:
                pass  # essa placa não informa isso (ex.: ventoinha parada em notebook)
        if self._name:
            out["gn"] = self._name
        return out


class Monitor:
    def __init__(self, psutil_mod=None, gpu=None, cpu_temp=None, period: float = PERIOD_S):
        if psutil_mod is None:
            import psutil as psutil_mod
        self.ps = psutil_mod
        self.gpu = gpu if gpu is not None else NvidiaGpu()
        if cpu_temp is None:
            cpu_temp = LhmCpuTemp() if sys.platform == "win32" else SensorsCpuTemp(self.ps)
        self.cpu_temp = cpu_temp
        self.period = period
        self._lock = threading.Lock()
        self._seen: float | None = None   # último "on":1 do aparelho
        self._last: float | None = None   # última amostra mandada
        self.ps.cpu_percent(interval=None)  # a primeira chamada sempre dá 0: prepara

    def on_device(self, msg: dict, now: float) -> None:
        if msg.get("t") != "mon":
            return
        with self._lock:
            if msg.get("on"):
                if self._seen is None:
                    log.info("Monitor: app aberto no aparelho")
                self._seen = now
            else:
                if self._seen is not None:
                    log.info("Monitor: app fechado no aparelho")
                self._seen = None
                self._last = None

    def watching(self, now: float) -> bool:
        with self._lock:
            return self._seen is not None and now - self._seen <= WATCH_S

    def sample(self) -> dict:
        s = read_cpu_ram(self.ps)
        t = self.cpu_temp()
        if t is not None:
            s["ct"] = t
        s.update(self.gpu.read())
        return s

    def step(self, now: float) -> bytes | None:
        """Amostra nova se o aparelho está olhando e já deu o período; senão None."""
        if not self.watching(now):
            return None
        with self._lock:
            if self._last is not None and now - self._last < self.period - 0.05:
                return None
            self._last = now
        return monitor_msg(self.sample())
