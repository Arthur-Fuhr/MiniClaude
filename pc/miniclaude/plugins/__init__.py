"""Plugins (apps) do MiniClaude: já vêm dentro do programa; a pessoa escolhe quais instalar.

Instalar = ligar e preparar o que for preciso fora do MiniClaude (no CS2: o arquivo de Game
State Integration dentro do jogo). Remover = desligar e apagar só o que o MiniClaude colocou.
O app "Claude" é o de sempre e não sai.
"""
from __future__ import annotations

import logging
import secrets
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from ..protocol import apps_msg
from . import cs2_paths

log = logging.getLogger(__name__)


class PluginError(Exception):
    """Não deu pra instalar (mensagem pronta pra mostrar à pessoa)."""


@dataclass(frozen=True)
class PluginInfo:
    id: str
    name: str
    description: str
    optional: bool


CLAUDE = PluginInfo("claude", "Claude",
                    "Uso do Claude Code: limite de 5h e semanal, sessões, o que está fazendo "
                    "agora e avisos de pronto / esperando você.", optional=False)
CS2 = PluginInfo("cs2", "CS2 (Counter-Strike 2)",
                 "Cronômetro da bomba com bip e luz vermelha, vida, colete, dinheiro e kills do "
                 "round. Usa a integração oficial da Valve (Game State Integration), a mesma de "
                 "programas como o da Logitech: não lê a memória do jogo.", optional=True)
MONITOR = PluginInfo("monitor", "Monitor do PC",
                     "Uso de CPU, GPU e RAM, temperaturas e um gráfico do último minuto, pra "
                     "deixar do lado enquanto joga ou compila. Só lê enquanto o app está aberto "
                     "no aparelho.", optional=True)
PLUGINS = [CLAUDE, CS2, MONITOR]


def find(pid: str) -> PluginInfo | None:
    return next((p for p in PLUGINS if p.id == pid), None)


def enabled_ids(cfg: dict) -> list[str]:
    """Apps opcionais instalados, na ordem da lista PLUGINS."""
    on = set(cfg.get("plugins", []))
    return [p.id for p in PLUGINS if p.optional and p.id in on]


def is_installed(cfg: dict, pid: str) -> bool:
    p = find(pid)
    return p is not None and (not p.optional or pid in cfg.get("plugins", []))


# ---------- CS2 ----------

def cs2_cfg_dir(cfg: dict) -> Path | None:
    """Pasta cfg do CS2: a escolhida à mão (se ainda existe) ou a que a Steam diz."""
    chosen = cfg.get("cs2_dir") or ""
    if chosen and Path(chosen).is_dir():
        return Path(chosen)
    return cs2_paths.find_cfg_dir()


def _cs2_token(cfg: dict) -> str:
    if not cfg.get("cs2_token"):
        cfg["cs2_token"] = secrets.token_urlsafe(16)
    return cfg["cs2_token"]


def status(cfg: dict, pid: str) -> tuple[bool, str]:
    """(instalado?, texto da situação pra janela Apps)."""
    if pid == "claude":
        return True, "Sempre ligado."
    if pid == "monitor":
        if not is_installed(cfg, "monitor"):
            return False, "Clique em Instalar e abra o app Monitor no aparelho."
        return True, ("Ligado ✓  Temperatura da CPU só com o LibreHardwareMonitor aberto "
                      "(servidor web na porta 8085).")
    if pid != "cs2":
        return False, ""
    d = cs2_cfg_dir(cfg)
    if not is_installed(cfg, "cs2"):
        if d is None:
            return False, "CS2 não encontrado neste PC. Dá pra escolher a pasta do jogo."
        return False, "CS2 encontrado. Clique em Instalar: o MiniClaude coloca o arquivo no jogo."
    if d is None:
        return True, "Ligado, mas o CS2 não foi encontrado. Escolha a pasta do jogo."
    if not (d / cs2_paths.CFG_NAME).exists():
        return True, "Ligado, mas o arquivo sumiu do jogo. Clique em Reinstalar."
    return True, "Instalado no jogo ✓  Se o CS2 estiver aberto, feche e abra de novo."


def install(cfg: dict, pid: str, cfg_dir: Path | None = None) -> str:
    """Liga o plugin e prepara o que precisa. Devolve a mensagem pra pessoa.

    No CS2, se o jogo não for achado o plugin fica ligado mesmo assim (o arquivo é colocado
    quando o jogo aparecer) e levanta PluginError explicando.
    """
    p = find(pid)
    if p is None or not p.optional:
        return "Esse app já vem ligado."
    if pid not in cfg["plugins"]:
        cfg["plugins"] = [*cfg.get("plugins", []), pid]
    if pid == "cs2":
        if cfg_dir is not None:
            cfg["cs2_dir"] = str(cfg_dir)
        d = cfg_dir or cs2_cfg_dir(cfg)
        if d is None:
            raise PluginError("Não achei o CS2 neste PC. Escolha a pasta do jogo "
                              "(…\\Counter-Strike Global Offensive).")
        try:
            path = cs2_paths.write_cfg(d, _cs2_token(cfg))
        except OSError as e:
            raise PluginError(f"Não consegui gravar o arquivo no jogo: {e}") from e
        log.info("CS2: arquivo de integração gravado em %s", path)
        return "Pronto! Se o CS2 estiver aberto, feche e abra de novo."
    return "Pronto!"


def uninstall(cfg: dict, pid: str) -> str:
    p = find(pid)
    if p is None or not p.optional:
        return "Esse app não sai."
    cfg["plugins"] = [x for x in cfg.get("plugins", []) if x != pid]
    if pid == "cs2":
        d = cs2_cfg_dir(cfg)
        if d is not None and cs2_paths.remove_cfg(d):
            log.info("CS2: arquivo de integração apagado de %s", d)
    return "Removido."


def heal(cfg: dict) -> bool:
    """CS2 ligado mas sem o arquivo no jogo (jogo instalado depois, pasta limpa por update):
    coloca de novo. True se gravou."""
    if not is_installed(cfg, "cs2"):
        return False
    d = cs2_cfg_dir(cfg)
    if d is None:
        return False
    path = d / cs2_paths.CFG_NAME
    try:
        if path.read_text(encoding="utf-8") == cs2_paths.cfg_text(_cs2_token(cfg)):
            return False  # já está lá, igual à versão atual
    except OSError:
        pass
    try:
        cs2_paths.write_cfg(d, _cs2_token(cfg))
        log.info("CS2: arquivo de integração recolocado em %s", d)
        return True
    except OSError:
        log.exception("CS2: não consegui recolocar o arquivo de integração")
        return False


# ---------- rodando junto com o daemon ----------

DEBUG_MAX_BYTES = 2_000_000


def _debug_capture(p: dict) -> None:
    """Guarda o que o CS2 mandou (com a hora) em cs2_debug.jsonl, pra conferir atraso e
    campos. Sem o token. Passou de 2 MB: vira .old e começa outro."""
    try:
        import json
        from .. import paths
        path = paths.app_dir() / "cs2_debug.jsonl"
        if path.exists() and path.stat().st_size > DEBUG_MAX_BYTES:
            path.replace(path.with_suffix(".old"))
        clean = {k: v for k, v in p.items() if k != "auth"}
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": round(time.time(), 3), "p": clean}, ensure_ascii=False) + "\n")
    except Exception:
        log.debug("falha guardando o debug do CS2", exc_info=True)

class PluginHost:
    """Liga e desliga o que os plugins precisam enquanto o programa roda e junta as
    mensagens deles pro aparelho (o Daemon chama messages() a cada ciclo)."""

    def __init__(self, cfg: dict, clock=time.monotonic, gsi_port: int = cs2_paths.GSI_PORT,
                 monitor_factory=None):
        self.cfg = cfg
        self.clock = clock
        self.gsi_port = gsi_port
        self._cs2_state = None
        self._cs2_server = None
        self._monitor_factory = monitor_factory
        self._monitor = None
        self._mon_stop: threading.Event | None = None
        self._mon_pending: bytes | None = None
        self._mon_lock = threading.Lock()

    def apply(self) -> None:
        """Acompanha o que está instalado agora (chamar depois de instalar/remover)."""
        want_cs2 = is_installed(self.cfg, "cs2")
        if want_cs2 and self._cs2_server is None:
            self._start_cs2()
        elif not want_cs2 and self._cs2_server is not None:
            self._cs2_server.shutdown()
            self._cs2_server.server_close()
            self._cs2_server = None
            self._cs2_state = None
        want_mon = is_installed(self.cfg, "monitor")
        if want_mon and self._monitor is None:
            self._start_monitor()
        elif not want_mon and self._monitor is not None:
            self._stop_monitor()

    # ---------- Monitor do PC ----------

    def _start_monitor(self) -> None:
        factory = self._monitor_factory
        if factory is None:
            from .monitor import Monitor as factory
        try:
            self._monitor = factory()
        except Exception:
            log.exception("Monitor: não deu pra começar (psutil faltando?)")
            return
        stop = self._mon_stop = threading.Event()

        def loop():  # thread própria: ler a GPU/LibreHardwareMonitor não atrasa a bomba do CS2
            while not stop.wait(0.25):
                try:
                    self.monitor_step(self.clock())
                except Exception:
                    log.exception("Monitor: erro lendo o PC")

        threading.Thread(target=loop, name="monitor", daemon=True).start()

    def _stop_monitor(self) -> None:
        if self._mon_stop is not None:
            self._mon_stop.set()
        self._mon_stop = None
        self._monitor = None
        with self._mon_lock:
            self._mon_pending = None

    def monitor_step(self, now: float) -> None:
        """Lê o PC se o app Monitor está aberto no aparelho (a thread chama a cada 0,25 s)."""
        m = self._monitor
        if m is None:
            return
        out = m.step(now)
        if out is not None:
            with self._mon_lock:
                self._mon_pending = out

    def on_device(self, msg: dict) -> None:
        """Mensagem do aparelho pros plugins: {"t":"mon","on":0|1} (app Monitor aberto)."""
        if msg.get("t") == "mon" and self._monitor is not None:
            self._monitor.on_device(msg, self.clock())

    def _start_cs2(self) -> None:
        from .cs2 import Cs2State, start_gsi_server
        state = Cs2State()
        token = _cs2_token(self.cfg)

        def on_payload(p):
            state.update(p, self.clock())
            _debug_capture(p)

        try:
            self._cs2_server = start_gsi_server(on_payload, token, port=self.gsi_port)
        except OSError:
            log.error("CS2: porta %d ocupada, o app CS2 não vai receber dados", self.gsi_port)
            return
        self._cs2_state = state
        log.info("CS2: esperando o jogo em 127.0.0.1:%d", self.gsi_port)

    def stop(self) -> None:
        self._stop_monitor()
        if self._cs2_server is not None:
            self._cs2_server.shutdown()
            self._cs2_server.server_close()
            self._cs2_server = None

    def wait(self, timeout: float) -> None:
        """Espera o jogo mandar algo novo (ou o timeout): a bomba vai pro aparelho na hora."""
        st = self._cs2_state
        if st is None:
            time.sleep(timeout)
            return
        st.changed.wait(timeout)
        st.changed.clear()

    def apps_message(self) -> bytes:
        return apps_msg(enabled_ids(self.cfg))

    def messages(self, now: float, heartbeat: bool) -> list[bytes]:
        """Mensagens novas dos plugins: quando algo muda, e todas no heartbeat."""
        out = []
        st = self._cs2_state
        if st is not None:
            changed = st.take_changed()
            if changed or heartbeat:
                m = st.message(now)
                if m is not None:
                    out.append(m)
        with self._mon_lock:
            if self._mon_pending is not None:
                out.append(self._mon_pending)
                self._mon_pending = None
        return out
