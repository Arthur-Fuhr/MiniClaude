"""Loop principal: junta tokens, limites e ganchos e manda pro aparelho."""
from __future__ import annotations

import json
import logging
import threading
import time
from datetime import date, datetime

from .alerts import handle_hook_event
from .activity import ActivityReader
from .pace import PaceTracker
from .protocol import (SID_LEN, accounts_msg, clear_msg, now_msg, pace_msg, parse_device_line,
                       renew_msg, sessions_msg, time_msg, usage_msg)
from .sessions import SessionTracker
from .updater import HELLO_WAIT_S

log = logging.getLogger(__name__)

HEARTBEAT_S = 5
LIMITS_EVERY_S = 300          # o endpoint de uso devolve 429 se consultado a cada minuto
LIMITS_MAX_BACKOFF_S = 1800
LIMITS_STALE_S = 1800
MAX_ALERTS = 4
# Bip de "limite renovou" só se o reset foi agora há pouco (PC que dormiu não bipa atrasado).
RENEW_WINDOW_S = 120
# Escrita no transcript até X s depois do aviso ainda é do próprio pedido de permissão.
WAITING_GRACE_S = 5


class LockedLink:
    """O mesmo link, mas um envio por vez: o CS2 manda a bomba de outra thread, na hora."""

    def __init__(self, link):
        self._link = link
        self._send_lock = threading.Lock()

    def send(self, data: bytes) -> bool:
        with self._send_lock:
            return self._link.send(data)

    def __getattr__(self, name):
        return getattr(self._link, name)


class Daemon:
    def __init__(self, link, tally, token_getter, fetch, today=date.today, wall=time.time):
        self.link = link
        self.tally = tally
        self.token_getter = token_getter
        self.fetch = fetch
        self.today = today
        self.wall = wall
        self._waiting: dict[str, float] = {}
        self.sessions = SessionTracker(last_write=getattr(tally, "last_write", None))
        self.activity = ActivityReader()
        self.pace = PaceTracker()
        self._events: list[dict] = []
        self._lock = threading.Lock()
        self._limits = None
        self._limits_at: float | None = None
        self._next_limits = None
        self._fails = 0
        self._no_login = False
        self._next_beat = None
        self._now_msg: bytes | None = None
        self._alerts: list[tuple[str, bytes]] = []  # (sid, mensagem), igual à fila do firmware
        self._renewed: set[tuple[str, float]] = set()  # (janela, reset_at) que já bipou
        # Item "Conta" das Configurações do aparelho (a bandeja liga esses dois):
        # accounts() -> ([(id, nome curto)], id ativo); on_account_request(id) troca a conta.
        self.accounts = None
        self.on_account_request = None
        self._accts_sent: bytes | None = None
        # Plugins (apps opcionais, ex.: CS2): a bandeja liga um PluginHost aqui.
        self.plugins = None
        # Aprovar pelo aparelho (gancho PermissionRequest): o servidor HTTP chama ask().
        from .permission import PermissionBroker
        # Atualizador (a bandeja liga): confere o firmware do aparelho a cada conexão.
        self.updater = None
        self._fw: str | None = None         # versão que o aparelho disse no "hello"
        self._fw_since: float | None = None  # quando conectou (esperando o "hello")
        self.permissions = PermissionBroker(connected=lambda: bool(getattr(self.link, "connected", False)))

    def status(self) -> dict:
        lim = self._limits
        return {"connected": bool(getattr(self.link, "connected", False)),
                "h5": lim.h5 if lim else None, "wk": lim.wk if lim else None,
                "tok": self.tally.tokens_on(self.today())}

    def set_token_getter(self, fn) -> None:
        self.token_getter = fn
        self._next_limits = None  # consulta de novo no próximo ciclo

    def switch_account(self, token_getter) -> None:
        """Outra conta: esquece os limites e o ritmo da anterior e consulta já."""
        self.token_getter = token_getter
        self._limits = None
        self._limits_at = None
        self._fails = 0
        self.pace = PaceTracker()
        self._next_limits = None

    # chamado pela thread do servidor HTTP
    def on_hook_event(self, event: dict) -> None:
        with self._lock:
            self._events.append(event)

    def safe_tick(self, now: float) -> None:
        try:
            self.tick(now)
        except Exception:
            log.exception("erro no ciclo (continuando)")

    def _check_firmware(self, now: float, just_connected: bool) -> None:
        """Ao conectar: pergunta a versão; firmware velho ou sem resposta -> grava o da release."""
        up = self.updater
        if up is None:
            return
        if just_connected:
            self._fw, self._fw_since = None, now
            self.link.send(b'{"t":"ping"}\n')
            return
        if self._fw_since is None or up.busy:
            return
        if self._fw is None and now - self._fw_since < HELLO_WAIT_S:
            return
        self._fw_since = None  # uma vez por conexão
        fw, port, link = self._fw, getattr(self.link, "port", None), self.link
        if not port:
            return

        def run():
            url = up.firmware_needed(fw)
            if url:
                log.info("aparelho %s: firmware %s, gravando o da última release",
                         port, fw or "desconhecido")
                up.update_firmware(port, url, link.pause, link.resume)

        threading.Thread(target=run, name="firmware", daemon=True).start()

    def tick(self, now: float) -> None:
        if self.updater is not None and self.updater.busy:
            return  # gravando o firmware: a porta é do atualizador
        replay = self.link.take_just_connected()
        self._check_firmware(now, replay)
        for raw in self.link.read_lines():
            msg = parse_device_line(raw)
            if not msg:
                continue
            if msg["t"] == "hello":
                log.info("aparelho ligou (fw %s)", msg.get("fw"))
                self._fw = str(msg.get("fw") or "0")
                replay = True
            elif msg["t"] == "ack" and self._alerts:
                self._alerts.pop(0)
            elif msg["t"] == "use_acct":
                self._account_request(msg.get("id"))
            elif msg["t"] in ("perm", "ask"):
                self.permissions.on_device(msg)
            elif self.plugins is not None:
                try:
                    self.plugins.on_device(msg)  # "media" (Musica), "dc" (Discord), "mon" (Monitor)
                except Exception:
                    log.exception("erro no comando do aparelho pro plugin")

        with self._lock:
            events, self._events = self._events, []
        for ev in events:
            log.info("evento %s (%s)", ev.get("hook_event_name"), str(ev.get("session_id", ""))[:8])
            sid = ev.get("session_id")
            self.sessions.on_event(ev, self.wall())
            if ev.get("hook_event_name") == "UserPromptSubmit":
                self.activity.forget(ev.get("transcript_path"))
            if self.plugins is not None:
                try:
                    self.plugins.on_hook_event(ev)  # ex.: luz do Claude no Home Assistant
                except Exception:
                    log.exception("erro no plugin com o evento do Claude")
            msgs = handle_hook_event(ev)
            for m in msgs:
                self._track(m)
                self.link.send(m)
            if msgs and isinstance(sid, str):
                if any(b'"kind":"waiting"' in m for m in msgs):
                    self._waiting[sid] = self.wall()
                else:
                    self._waiting.pop(sid, None)

        for m in self.permissions.take_messages():
            self.link.send(m)

        self._check_renew()
        if self._next_limits is None or now >= self._next_limits:
            # agenda a próxima ANTES de chamar fora: se der exceção, não tenta de novo a cada ciclo
            self._next_limits = now + LIMITS_EVERY_S
            try:
                self._refresh_limits(now)
            except Exception:
                self._fails += 1
                self._next_limits = now + min(LIMITS_EVERY_S * 2 ** self._fails, LIMITS_MAX_BACKOFF_S)
                log.exception("erro consultando o limite do plano")
        lim = self._limits
        if lim is not None:
            stale = self._limits_at is not None and now - self._limits_at > LIMITS_STALE_S
            window_over = lim.reset_5h_at is not None and self.wall() > lim.reset_5h_at
            if stale or window_over:
                self._limits = None  # número velho (ou de uma janela de 5h que já acabou): melhor "--%"

        beat = replay or self._next_beat is None or now >= self._next_beat
        self._send_plugins(now, beat)
        if beat:
            self._next_beat = now + HEARTBEAT_S
            self._clear_answered_permissions()
            self._send_status()
            self._send_accounts(force=replay)
            if replay:
                if self._now_msg:
                    self.link.send(self._now_msg)
                for _, m in self._alerts:
                    self.link.send(m)

    def pump_plugins(self, now: float) -> None:
        """Thread própria (bandeja): manda o que mudou nos plugins sem esperar o ciclo
        principal, que às vezes demora (consulta do limite, leitura dos transcripts)."""
        if self.plugins is None:
            return
        try:
            for m in self.plugins.messages(now, False):
                self.link.send(m)
        except Exception:
            log.exception("erro nas mensagens dos plugins")

    def _send_plugins(self, now: float, beat: bool) -> None:
        if self.plugins is None:
            return
        try:
            if beat:
                self.link.send(self.plugins.apps_message())
            for m in self.plugins.messages(now, beat):
                self.link.send(m)
        except Exception:
            log.exception("erro nas mensagens dos plugins")

    def _check_renew(self) -> None:
        """A janela de 5h (ou a semana) acabou agora: manda um "renew" (o aparelho bipa)."""
        lim = self._limits
        if lim is None:
            return
        wall = self.wall()
        for window, at in (("5h", lim.reset_5h_at), ("wk", lim.wk_reset_at)):
            if at is None or (window, at) in self._renewed:
                continue
            if 0 <= wall - at <= RENEW_WINDOW_S:
                self._renewed.add((window, at))
                log.info("limite %s renovou", window)
                self.link.send(renew_msg(window))
            elif wall - at > RENEW_WINDOW_S:
                self._renewed.add((window, at))  # passou faz tempo: não bipa mais

    def _send_accounts(self, force: bool) -> None:
        if self.accounts is None:
            return
        try:
            items, active = self.accounts()
        except Exception:
            log.exception("erro lendo as contas")
            return
        m = accounts_msg(items, active)
        if force or m != self._accts_sent:
            self._accts_sent = m
            self.link.send(m)

    def _account_request(self, pid) -> None:
        """O aparelho pediu outra conta (Configurações → Conta)."""
        if self.accounts is None or self.on_account_request is None or not isinstance(pid, str):
            return
        try:
            ids = [i for i, _ in self.accounts()[0]]
        except Exception:
            log.exception("erro lendo as contas")
            return
        if pid not in ids:
            return
        log.info("aparelho pediu a conta %s", pid)
        try:
            self.on_account_request(pid)
        except Exception:
            log.exception("erro trocando de conta pelo aparelho")
        self._next_beat = None  # manda a conta nova já no próximo ciclo

    def _refresh_limits(self, now: float) -> None:
        """Consulta o limite do plano. O endpoint devolve 429 se consultado demais:
        a cada 5 min, e quando falha espera 10, 20, 30 min mantendo o último valor bom."""
        getter = self.token_getter
        token = getter()
        self._no_login = not token
        if not token:
            self._limits = None
            self._next_limits = now + LIMITS_EVERY_S
            return
        lim = self.fetch(token)
        if getter is not self.token_getter:
            return  # trocou de conta durante a consulta: esse número é da conta antiga
        if lim is None:
            self._fails += 1
            self._next_limits = now + min(LIMITS_EVERY_S * 2 ** self._fails, LIMITS_MAX_BACKOFF_S)
            log.warning("consulta do limite falhou (%d seguidas); próxima em %d s",
                        self._fails, self._next_limits - now)
            return
        self._fails = 0
        self._limits, self._limits_at = lim, now
        self._next_limits = now + LIMITS_EVERY_S
        self.pace.add(self.wall(), lim)

    def _send_status(self) -> None:
        self.tally.scan()
        lim = self._limits
        rst = None
        if lim:
            rst = lim.reset_5h_s
            if lim.reset_5h_at is not None:  # conta pelo relógio entre uma consulta e outra
                rst = max(0, int(lim.reset_5h_at - self.wall()))
        self.link.send(usage_msg(lim.h5 if lim else None, lim.wk if lim else None,
                                 self.tally.tokens_on(self.today()), rst, nl=self._no_login))
        local = datetime.now().astimezone()
        self.link.send(time_msg(int(local.timestamp()), int(local.utcoffset().total_seconds())))
        try:
            self._send_screens()
        except Exception:
            log.exception("erro montando as telas (o resto do ciclo continua)")

    def _send_screens(self) -> None:
        """Telas Sessões, Agora e Ritmo: o PC manda os textos prontos."""
        wall = self.wall()
        self.link.send(sessions_msg(self.sessions.items(wall)))
        cur = self.sessions.current(wall)
        if cur is None:
            m = now_msg("idle", n="", act="Nenhuma sessao", since=0)
        else:
            state = {"w": "working", "a": "waiting"}.get(cur["s"], "idle")
            if cur["s"] == "w":
                act = self.activity.last(cur.get("transcript")) or "Pensando..."
            else:
                act = "Esperando voce" if cur["s"] == "a" else "Parado"
            m = now_msg(state, n=cur["n"], act=act, since=int(wall - cur["since"]))
        self._now_msg = m
        self.link.send(m)
        self.link.send(pace_msg(*self.pace.lines(wall, self._limits, no_login=self._no_login),
                                warn=self.pace.warn(wall, self._limits)))

    def _clear_answered_permissions(self) -> None:
        """O usuário aprovou/negou no app: a sessão voltou a escrever no transcript."""
        last_write = getattr(self.tally, "last_write", None)
        if last_write is None:
            return
        for sid, asked_at in list(self._waiting.items()):
            wrote = last_write(sid)
            if wrote is not None and wrote > asked_at + WAITING_GRACE_S:
                del self._waiting[sid]
                self.sessions.mark_working(sid, self.wall())
                m = clear_msg(sid)
                self._track(m)
                self.link.send(m)

    def _track(self, m: bytes) -> None:
        d = json.loads(m)
        if d["t"] == "now":
            self._now_msg = m
        elif d["t"] == "alert":
            self._alerts = [a for a in self._alerts if a[0] != d["sid"]] + [(d["sid"], m)]
            self._alerts = self._alerts[-MAX_ALERTS:]
        elif d["t"] == "clear":
            self._alerts = [a for a in self._alerts if a[0] != d["sid"][:SID_LEN]]


def build_daemon(cfg: dict, claude_dir, login_dir=None):
    """Monta o Daemon real (USB, transcripts, login) a partir da configuração.

    claude_dir: pasta do Claude Code do terminal (transcripts = tokens de hoje).
    login_dir: pasta do login da conta escolhida (limites); por padrão a mesma.
    """
    from .claude_data import TokenTally
    from .serial_link import SerialLink, find_port
    from .usage_api import TokenStore, fetch_limits

    login_dir = claude_dir if login_dir is None else login_dir
    token_getter = TokenStore(login_dir).get if cfg["account_connected"] else (lambda: None)
    if cfg["account_connected"] and not token_getter():
        log.warning("login do Claude não encontrado: limite do plano vai aparecer como --%")
    port_finder = (lambda: cfg["port"]) if cfg["port"] else find_port
    return Daemon(SerialLink(port_finder=port_finder), TokenTally(claude_dir / "projects"),
                  token_getter, fetch_limits)


def main(argv=None) -> int:
    import argparse
    from pathlib import Path

    from .config import load_config, save_config
    from .hook_server import PORT, start_hook_server

    ap = argparse.ArgumentParser(prog="miniclaude")
    ap.add_argument("--connect-account", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--log", help="grava o log neste arquivo (útil com pythonw, que não tem console)")
    args = ap.parse_args(argv)
    if args.log:
        from pathlib import Path as _P
        _P(args.log).parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(message)s", datefmt="%H:%M:%S",
                        filename=args.log, encoding="utf-8")

    cfg = load_config()
    if args.connect_account:
        ans = input("Conectar à sua conta do Claude para ver o limite do plano? [s/N] ")
        cfg["account_connected"] = ans.strip().lower() in ("s", "sim", "y", "yes")
        save_config(None, cfg)

    from .account import find_profile, profiles
    claude_dir = Path.home() / ".claude"
    prof = find_profile(profiles(), cfg["active_account"])
    d = build_daemon(cfg, claude_dir, prof.claude_dir)
    try:
        start_hook_server(d.on_hook_event, on_permission=d.permissions.ask)
    except OSError:
        log.error("porta %d ocupada: o MiniClaude já está rodando?", PORT)
        return 1
    log.info("MiniClaude rodando. Ctrl+C para sair.")
    try:
        while True:
            d.safe_tick(time.monotonic())
            time.sleep(0.2)
    except KeyboardInterrupt:
        return 0
