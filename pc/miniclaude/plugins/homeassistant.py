"""Plugin Casa (Home Assistant): luzes, tomadas, cenas e sensores no app Casa do aparelho, e
uma luz que muda de cor com o Claude (trabalhando, pronto, esperando você).

Usa a API REST oficial do Home Assistant com um "token de acesso de longa duração" que a
pessoa cria no perfil dela no HA. O token fica só no PC; pro aparelho vão só nomes curtos e
estados (mensagem "ha").
"""
from __future__ import annotations

import json
import logging
import threading
import time
import unicodedata
import urllib.error
import urllib.request

from ..protocol import ha_msg

log = logging.getLogger(__name__)

POLL_S = 10
RETRY_S = 30
MAX_ITEMS = 10
NAME_MAX = 14

# domínio -> letra do tipo pro aparelho (a ordem é a da lista na tela)
KINDS = {"light": "L", "switch": "S", "input_boolean": "S", "fan": "F", "scene": "C",
         "script": "R", "sensor": "T"}
SENSOR_CLASSES = {"temperature", "humidity"}

# cores da luz do Claude (rgb) por evento do Claude Code
CLAUDE_COLORS = {"UserPromptSubmit": (40, 90, 255),   # trabalhando: azul
                 "Stop": (0, 200, 60),                # pronto: verde
                 "Notification": (255, 120, 0)}       # esperando você: laranja


def _ascii(s, n: int) -> str:
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(ch for ch in s if 32 <= ord(ch) < 127)
    return " ".join(s.split())[:n].strip()


def pick_entities(states: list[dict], only: list[str] | None = None) -> list[dict]:
    """O que aparece no aparelho: [{"id", "name", "kind", "state"}], no máximo MAX_ITEMS.
    only = lista de entity_id escolhida pela pessoa (na ordem dela); vazia = automático."""
    by_id = {s.get("entity_id"): s for s in states if isinstance(s, dict)}
    if only:
        chosen = [by_id[e] for e in only if e in by_id]
    else:
        order = list(KINDS)
        chosen = []
        for s in states:
            dom = str(s.get("entity_id", "")).split(".")[0]
            if dom not in KINDS:
                continue
            if dom == "sensor" and (s.get("attributes") or {}).get("device_class") not in SENSOR_CLASSES:
                continue
            if s.get("state") in ("unavailable", "unknown") and dom != "scene":
                continue
            chosen.append(s)
        chosen.sort(key=lambda s: order.index(str(s["entity_id"]).split(".")[0]))
    out = []
    for s in chosen[:MAX_ITEMS]:
        eid = str(s.get("entity_id"))
        dom = eid.split(".")[0]
        attrs = s.get("attributes") or {}
        name = _ascii(attrs.get("friendly_name") or eid.split(".", 1)[-1], NAME_MAX)
        st = str(s.get("state", ""))
        if dom == "sensor":
            unit = _ascii(attrs.get("unit_of_measurement", ""), 3)  # "°C" vira "C"
            try:
                st = f"{float(st):.1f}{unit}"
            except ValueError:
                st = _ascii(st, 6)
        elif dom in ("scene", "script"):
            st = ""
        else:
            st = "on" if st == "on" else "off"
        out.append({"id": eid, "name": name or "?", "kind": KINDS.get(dom, "S"), "state": st})
    return out


def service_for(entity_id: str) -> tuple[str, str] | None:
    """O que segurar o botão faz: (domínio, serviço). Sensor: nada."""
    dom = entity_id.split(".")[0]
    if dom == "scene":
        return "scene", "turn_on"
    if dom == "script":
        return "script", "turn_on"
    if dom in ("light", "switch", "input_boolean", "fan"):
        return dom, "toggle"
    return None


class HAClient:
    def __init__(self, url: str, token: str, opener=None):
        self.url = url.rstrip("/")
        self.token = token
        self._open = opener or urllib.request.urlopen

    def _req(self, path: str, body: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.url + path, data=data,
                                     method="POST" if data is not None else "GET",
                                     headers={"Authorization": f"Bearer {self.token}",
                                              "Content-Type": "application/json"})
        with self._open(req, timeout=8) as r:
            return json.loads(r.read() or b"null")

    def states(self) -> list[dict]:
        return self._req("/api/states") or []

    def call(self, domain: str, service: str, data: dict) -> None:
        self._req(f"/api/services/{domain}/{service}", data)


class HAState:
    def __init__(self):
        self._lock = threading.Lock()
        self.status = "cfg"   # ok / cfg (falta endereço ou token) / auth (token recusado) / off
        self.items: list[dict] = []
        self._sent: bytes | None = None

    def set(self, status: str, items: list[dict] | None = None) -> None:
        with self._lock:
            self.status = status
            if items is not None:
                self.items = items

    def message(self) -> bytes:
        with self._lock:
            f = {"st": self.status}
            if self.status == "ok":
                f["it"] = [[i["name"], i["kind"], i["state"]] for i in self.items]
            return ha_msg(f)

    def take_changed(self) -> bool:
        m = self.message()
        with self._lock:
            changed, self._sent = m != self._sent, m
        return changed


class HAPlugin:
    """Lê os estados em intervalos, roda os comandos do aparelho e pinta a luz do Claude."""

    def __init__(self, cfg: dict, start_thread: bool = True, client_factory=HAClient,
                 clock=time.monotonic):
        self.cfg = cfg
        self.state = HAState()
        self._factory = client_factory
        self.clock = clock
        self._jobs: list = []
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._next = 0.0
        if start_thread:
            threading.Thread(target=self.run, name="homeassistant", daemon=True).start()

    def _client(self) -> HAClient | None:
        url, token = str(self.cfg.get("ha_url") or ""), str(self.cfg.get("ha_token") or "")
        return self._factory(url, token) if url and token else None

    # chamado pelo aparelho: {"t":"ha","a":índice}
    def command(self, index) -> None:
        if isinstance(index, int) and 0 <= index < len(self.state.items):
            eid = self.state.items[index]["id"]
            svc = service_for(eid)
            if svc:
                self._queue(svc[0], svc[1], {"entity_id": eid})

    # chamado pelo daemon a cada evento do Claude Code
    def on_hook_event(self, event: dict) -> None:
        light = str(self.cfg.get("ha_claude_light") or "")
        rgb = CLAUDE_COLORS.get(str(event.get("hook_event_name")))
        if light and rgb:
            self._queue("light", "turn_on", {"entity_id": light, "rgb_color": list(rgb),
                                             "brightness_pct": 70})

    def _queue(self, domain, service, data) -> None:
        with self._lock:
            self._jobs.append((domain, service, data))
        self._wake.set()

    def step(self) -> None:
        c = self._client()
        if c is None:
            self.state.set("cfg", [])
            return
        with self._lock:
            jobs, self._jobs = self._jobs, []
        try:
            for dom, svc, data in jobs:
                c.call(dom, svc, data)
                log.info("casa: %s.%s %s", dom, svc, data.get("entity_id"))
            if jobs or self.clock() >= self._next:
                only = [e.strip() for e in str(self.cfg.get("ha_entities") or "").split(",")
                        if e.strip()]
                self.state.set("ok", pick_entities(c.states(), only))
                self._next = self.clock() + POLL_S
        except urllib.error.HTTPError as e:
            log.warning("casa: o Home Assistant recusou (%s)", e.code)
            self.state.set("auth" if e.code in (401, 403) else "off")
            self._next = self.clock() + RETRY_S
        except Exception as e:
            log.warning("casa: não consegui falar com o Home Assistant (%s)", e)
            self.state.set("off")
            self._next = self.clock() + RETRY_S

    def run(self) -> None:
        while not self._stop.is_set():
            self.step()
            self._wake.wait(1.0)
            self._wake.clear()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
