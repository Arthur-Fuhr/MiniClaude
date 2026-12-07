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
MUSIC = PluginInfo("music", "Música (Spotify)",
                   "Mostra a música que está tocando no Spotify (ou no que estiver tocando no PC) "
                   "e controla pelo botão: 1 clique pausa, 2 pulam, 3 voltam. Usa os controles de "
                   "mídia do próprio sistema: sem login e sem senha do Spotify.", optional=True)
DISCORD = PluginInfo("discord", "Discord",
                     "Canal de voz, quem está falando e mudo/surdo no botão (1 clique = mudo, "
                     "2 cliques = surdo; LED vermelho com o mudo ligado). Usa o RPC oficial do "
                     "Discord com um app seu do Developer Portal: nada de token da conta.",
                     optional=True)
MONITOR = PluginInfo("monitor", "Monitor do PC",
                     "Uso de CPU, GPU e RAM, temperaturas e um gráfico do último minuto, pra "
                     "deixar do lado enquanto joga ou compila. Só lê enquanto o app está aberto "
                     "no aparelho.", optional=True)
TEAMS = PluginInfo("teams", "Microsoft Teams",
                   "Seu status (com a cor no LED), a próxima reunião com aviso 5 min antes e "
                   "quantos chats têm mensagem nova. 1 clique muta/desmuta o microfone do PC. "
                   "Usa o Microsoft Graph com um app seu no Azure: só leitura, sem senha "
                   "guardada.", optional=True)
WEATHER = PluginInfo("weather", "Clima",
                     "Tempo agora, máxima e mínima do dia, chance de chuva e as próximas horas, "
                     "no app Clima e na tela de descanso. Usa o Open-Meteo (grátis, sem "
                     "cadastro) e acha sua cidade pelo IP.", optional=True)
HOME = PluginInfo("homeassistant", "Casa (Home Assistant)",
                  "Luzes, tomadas, cenas e sensores do seu Home Assistant no app Casa: clique "
                  "passa, segurar liga/desliga ou roda a cena. E uma luz que fica azul com o "
                  "Claude trabalhando, verde quando termina e laranja quando espera você.",
                  optional=True)
PLUGINS = [CLAUDE, CS2, MUSIC, DISCORD, MONITOR, TEAMS, WEATHER, HOME]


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
    if pid == "music":
        if is_installed(cfg, "music"):
            return True, "Ligado ✓  Abra o Spotify e toque uma música."
        return False, "Clique em Instalar pra ver a música no aparelho."
    if pid == "discord":
        return _discord_status(cfg)
    if pid == "teams":
        return _teams_status(cfg)
    if pid == "homeassistant":
        if not (cfg.get("ha_url") and cfg.get("ha_token")):
            return False, ("Precisa do endereço do seu Home Assistant e de um token de acesso. "
                           "Clique em Configurar… pra ver o passo a passo.")
        if not is_installed(cfg, "homeassistant"):
            return False, "Configurado. Clique em Instalar."
        return True, "Ligado ✓  Abra o app Casa no aparelho."
    if pid == "weather":
        if is_installed(cfg, "weather"):
            return True, "Ligado ✓  A cidade vem do seu IP; o tempo atualiza a cada 10 min."
        return False, "Clique em Instalar pra ver o tempo no aparelho."
    if pid == "monitor":
        if not is_installed(cfg, "monitor"):
            return False, "Clique em Instalar e abra o app Monitor no aparelho."
        import sys
        if sys.platform != "win32":
            return True, "Ligado ✓  Abra o app Monitor no aparelho."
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
    if pid == "homeassistant" and not (cfg.get("ha_url") and cfg.get("ha_token")):
        raise PluginError("Antes clique em Configurar… e cole o endereço e o token do seu "
                          "Home Assistant.")
    if pid == "teams" and not cfg.get("teams_client_id"):
        raise PluginError("Antes clique em Configurar… e cole o Application (client) ID do "
                          "seu app no Azure.")
    if pid == "discord" and not discord_configured(cfg):
        raise PluginError("Antes clique em Configurar… e cole o Client ID e o Client Secret "
                          "do seu app do Discord.")
    if pid not in cfg["plugins"]:
        cfg["plugins"] = [*cfg.get("plugins", []), pid]
    if pid == "discord":
        return "Pronto! Na primeira vez o Discord abre uma janelinha: clique em Autorizar."
    if pid == "teams":
        return ("Pronto! Abra o app Teams no aparelho: ele mostra um código. Entre em "
                "microsoft.com/devicelogin, digite o código e entre com a conta de trabalho.")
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


# ---------- Discord ----------

def discord_configured(cfg: dict) -> bool:
    return bool(cfg.get("discord_client_id")) and bool(cfg.get("discord_client_secret"))


def _discord_status(cfg: dict) -> tuple[bool, str]:
    if not discord_configured(cfg):
        return False, ("Precisa de um app seu no Discord Developer Portal (uns 5 minutos). "
                       "Clique em Configurar… pra ver o passo a passo.")
    if not is_installed(cfg, "discord"):
        return False, "Configurado. Clique em Instalar."
    return True, ("Ligado ✓  Deixe o Discord aberto. Na primeira vez ele pede pra autorizar "
                  "o MiniClaude.")


def set_discord_credentials(cfg: dict, client_id: str, secret: str) -> str:
    cid, secret = client_id.strip(), secret.strip()
    if not cid.isdigit():
        raise PluginError("O Client ID é só número (ex.: 1234567890123456789).")
    if len(secret) < 16:
        raise PluginError("O Client Secret parece incompleto. Copie de novo no Developer Portal.")
    changed = (cid, secret) != (cfg.get("discord_client_id"), cfg.get("discord_client_secret"))
    cfg["discord_client_id"], cfg["discord_client_secret"] = cid, secret
    if changed:
        from .discord import TokenStore
        TokenStore().clear()  # autoriza de novo com o app novo
    return "Guardado só neste PC."


# ---------- Casa (Home Assistant) ----------

def set_ha_config(cfg: dict, url: str, token: str, entities: str = "", light: str = "") -> str:
    url, token = url.strip().rstrip("/"), token.strip()
    if not url.startswith(("http://", "https://")):
        raise PluginError("O endereço começa com http:// ou https:// "
                          "(ex.: http://homeassistant.local:8123).")
    if len(token) < 20:
        raise PluginError("O token parece incompleto. Crie de novo no seu perfil do Home "
                          "Assistant (Segurança → Tokens de acesso de longa duração).")
    cfg["ha_url"], cfg["ha_token"] = url, token
    cfg["ha_entities"] = ",".join(e.strip() for e in entities.split(",") if e.strip())
    cfg["ha_claude_light"] = light.strip()
    return "Guardado só neste PC."


# ---------- Teams ----------

def _teams_status(cfg: dict) -> tuple[bool, str]:
    if not cfg.get("teams_client_id"):
        return False, ("Precisa de um app seu no portal do Azure (uns 3 minutos). "
                       "Clique em Configurar… pra ver o passo a passo.")
    if not is_installed(cfg, "teams"):
        return False, "Configurado. Clique em Instalar."
    return True, ("Ligado ✓  Na primeira vez o aparelho mostra um código pra digitar em "
                  "microsoft.com/devicelogin.")


def set_teams_config(cfg: dict, client_id: str, tenant: str = "") -> str:
    import re
    cid, tenant = client_id.strip(), tenant.strip()
    if not re.fullmatch(r"[0-9a-fA-F]{8}-([0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}", cid):
        raise PluginError("O Application (client) ID tem o formato "
                          "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx. Copie de novo no portal.")
    if tenant and not re.fullmatch(r"[A-Za-z0-9.-]{3,}", tenant):
        raise PluginError("O Directory (tenant) ID parece errado. Pode deixar em branco.")
    changed = (cid, tenant) != (cfg.get("teams_client_id"), cfg.get("teams_tenant"))
    cfg["teams_client_id"], cfg["teams_tenant"] = cid, tenant
    if changed:
        from .teams import token_store
        token_store().clear()  # login de novo com o app novo
    return "Guardado só neste PC."


def uninstall(cfg: dict, pid: str) -> str:
    p = find(pid)
    if p is None or not p.optional:
        return "Esse app não sai."
    cfg["plugins"] = [x for x in cfg.get("plugins", []) if x != pid]
    if pid == "teams":
        from .teams import token_store
        token_store().clear()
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
                 music_backend=None, music_poll_s: float | None = None,
                 start_threads: bool = True, monitor_factory=None):
        self.cfg = cfg
        self.start_threads = start_threads
        self._discord = None
        self._teams = None
        self._weather = None
        self._home = None
        self.clock = clock
        self.gsi_port = gsi_port
        self._cs2_state = None
        self._cs2_server = None
        # music_backend: cria quem lê o sistema (testes passam um falso)
        self._music_backend = music_backend
        self._music_poll_s = music_poll_s
        self._music = None  # MusicWatcher rodando
        self._changed = threading.Event()  # algum plugin tem novidade pro aparelho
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
        want_music = is_installed(self.cfg, "music")
        if want_music and self._music is None:
            self._start_music()
        elif not want_music and self._music is not None:
            self._music.stop()
            self._music = None
        want_dc = is_installed(self.cfg, "discord")
        if want_dc and self._discord is None:
            from .discord import DiscordPlugin
            self._discord = DiscordPlugin(self.cfg, start_thread=self.start_threads)
        elif not want_dc and self._discord is not None:
            self._discord.stop()
            self._discord = None
        want_tm = is_installed(self.cfg, "teams")
        if want_tm and self._teams is None:
            from .teams import TeamsPlugin
            self._teams = TeamsPlugin(self.cfg, start_thread=self.start_threads)
        elif not want_tm and self._teams is not None:
            self._teams.stop()
            self._teams = None
        want_wx = is_installed(self.cfg, "weather")
        if want_wx and self._weather is None:
            from .weather import WeatherPlugin
            self._weather = WeatherPlugin(self.cfg, start_thread=self.start_threads)
        elif not want_wx and self._weather is not None:
            self._weather.stop()
            self._weather = None
        want_ha = is_installed(self.cfg, "homeassistant")
        if want_ha and self._home is None:
            from .homeassistant import HAPlugin
            self._home = HAPlugin(self.cfg, start_thread=self.start_threads)
        elif not want_ha and self._home is not None:
            self._home.stop()
            self._home = None
        want_mon = is_installed(self.cfg, "monitor")
        if want_mon and self._monitor is None:
            self._start_monitor()
        elif not want_mon and self._monitor is not None:
            self._stop_monitor()

    def _start_music(self) -> None:
        from .music import POLL_S, MusicState, MusicWatcher, default_backend
        try:
            backend = (self._music_backend or default_backend)()
        except Exception:
            log.exception("Música: não consegui usar os controles de mídia do sistema")
            return
        w = MusicWatcher(backend, MusicState(self._changed), clock=self.clock,
                         poll_s=self._music_poll_s or POLL_S)
        w.start()
        self._music = w
        log.info("Música: lendo o que toca no PC")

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

    def _start_cs2(self) -> None:
        from .cs2 import Cs2State, start_gsi_server
        state = Cs2State()
        state.changed = self._changed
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
        if self._discord is not None:
            self._discord.stop()
            self._discord = None
        if self._teams is not None:
            self._teams.stop()
            self._teams = None
        if self._weather is not None:
            self._weather.stop()
            self._weather = None
        if self._home is not None:
            self._home.stop()
            self._home = None
        self._stop_monitor()
        if self._cs2_server is not None:
            self._cs2_server.shutdown()
            self._cs2_server.server_close()
            self._cs2_server = None
        if self._music is not None:
            self._music.stop()
            self._music = None

    def wait(self, timeout: float) -> None:
        """Espera um plugin ter novidade (ou o timeout): a bomba e a música vão na hora."""
        self._changed.wait(timeout)
        self._changed.clear()

    def on_device(self, msg: dict) -> None:
        """Comando do aparelho pra um plugin. Música: {"t":"media","a":"toggle"|"next"|"prev"};
        Discord: {"t":"dc","a":"mute"|"deaf"}; Teams: {"t":"tm","a":"mute"}; Monitor: {"t":"mon","on":0|1} (app aberto)."""
        if msg.get("t") == "media" and self._music is not None:
            self._music.command(msg.get("a"))
        elif msg.get("t") == "mon" and self._monitor is not None:
            self._monitor.on_device(msg, self.clock())
        elif msg.get("t") == "dc" and self._discord is not None:
            a = msg.get("a")
            if a in ("mute", "deaf"):
                self._discord.client.command(a)
        elif msg.get("t") == "ha" and self._home is not None:
            self._home.command(msg.get("a"))
        elif msg.get("t") == "tm" and self._teams is not None and msg.get("a") == "mute":
            self._teams.client.command("mute")

    def on_hook_event(self, event: dict) -> None:
        """Evento do Claude Code (pra luz do Claude no Home Assistant)."""
        if self._home is not None:
            self._home.on_hook_event(event)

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
        w = self._music
        if w is not None:
            if w.state.take_changed() or heartbeat:
                m = w.state.message(now)
                if m is not None:
                    out.append(m)
        dc = self._discord
        if dc is not None and (dc.state.take_changed() or heartbeat):
            out.append(dc.state.message())
        t = self._teams
        if t is not None and (t.state.take_changed() or heartbeat):
            out.append(t.state.message())
        ha = self._home
        if ha is not None and (ha.state.take_changed() or heartbeat):
            out.append(ha.state.message())
        wx = self._weather
        if wx is not None and (wx.state.take_changed() or heartbeat):
            m = wx.state.message()
            if m is not None:
                out.append(m)
        with self._mon_lock:
            if self._mon_pending is not None:
                out.append(self._mon_pending)
                self._mon_pending = None
        return out
