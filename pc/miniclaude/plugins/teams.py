"""Plugin Teams: status (presença), próxima reunião e chats não lidos pelo Microsoft Graph, e
o botão do aparelho muta/desmuta o microfone do PC.

Como funciona: a pessoa registra um app dela no portal do Azure (Entra ID), como "cliente
público", e cola o Application (client) ID na janela Apps. O login é pelo "código de
dispositivo": o aparelho e a janela mostram um código, a pessoa abre
microsoft.com/devicelogin, digita e entra com a conta de trabalho. Senha nunca passa pelo
MiniClaude; só o token fica no PC (teams_token.json).

Permissões (todas só leitura): Presence.Read, Calendars.Read, Chat.Read, User.Read e
offline_access (pra não pedir login de novo). Em empresa que não deixa o usuário autorizar
app sozinho, o login para em "precisa do administrador".

Pro aparelho só vão o status, o nome curto da reunião, os minutos até ela, quantos chats têm
mensagem nova e o mudo (mensagem "tm"). Nada de conteúdo de mensagem.

Mudo: muta o microfone do sistema (PulseAudio/PipeWire pelo pactl no Linux), não o botão do
Teams. Vale pra qualquer reunião; o ícone do Teams na tela não muda junto.
"""
from __future__ import annotations

import json
import logging
import queue
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Callable

from ..protocol import teams_msg
from .discord import TokenStore as _JsonStore
from .music import ascii_text

log = logging.getLogger(__name__)

LOGIN_URL = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0"
GRAPH = "https://graph.microsoft.com/v1.0"
DEVICE_URL = "microsoft.com/devicelogin"
PORTAL_URL = "https://entra.microsoft.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade"
SCOPES = "offline_access User.Read Presence.Read Calendars.Read Chat.Read"
DEFAULT_TENANT = "organizations"

PRESENCE_S = 30
CHATS_S = 60
CALENDAR_S = 300
MIC_S = 1.0
RETRY_S = 60
LOOKAHEAD_H = 12
TITLE_MAX = 24

# availability / activity do Graph -> uma letra pro aparelho
_AVAIL = {"Available": "A", "AvailableIdle": "A", "Busy": "B", "BusyIdle": "B",
          "DoNotDisturb": "D", "Away": "W", "BeRightBack": "W", "Offline": "O"}
_MEETING = {"InAMeeting", "InACall", "InAConferenceCall", "Presenting", "UrgentInterruptionsOnly"}


class AuthError(Exception):
    """Login recusado ou expirado (mensagem pronta pra log)."""


class NeedsAdmin(AuthError):
    """A empresa não deixa o usuário autorizar o app: só o administrador do TI libera."""


def token_store() -> _JsonStore:
    from .. import paths
    return _JsonStore(paths.app_dir() / "teams_token.json")


# ---------- conversões (puras, testadas) ----------

def presence_code(availability: str | None, activity: str | None) -> str:
    """'A' disponível, 'B' ocupado, 'M' em reunião/chamada, 'D' não incomodar, 'W' ausente,
    'O' offline / desconhecido."""
    code = _AVAIL.get(availability or "", "O")
    if activity in _MEETING and code in ("A", "B", "D"):
        return "M" if activity != "UrgentInterruptionsOnly" else "D"
    return code


def _parse_utc(s: str) -> datetime:
    # o Graph manda "2026-12-07T13:00:00.0000000" (com Prefer: outlook.timezone="UTC")
    s = s.rstrip("Z")
    if "." in s:
        head, frac = s.split(".", 1)
        s = f"{head}.{frac[:6]}"
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


def next_meeting(events: list[dict], now: datetime) -> dict | None:
    """A reunião em andamento ou a próxima: {"title", "start", "end"} (datetimes UTC)."""
    best = None
    for ev in events:
        if ev.get("isCancelled") or ev.get("isAllDay") or ev.get("showAs") == "free":
            continue
        try:
            start = _parse_utc(ev["start"]["dateTime"])
            end = _parse_utc(ev["end"]["dateTime"])
        except (KeyError, TypeError, ValueError):
            continue
        if end <= now:
            continue
        if best is None or start < best["start"]:
            best = {"title": ev.get("subject") or "Reuniao", "start": start, "end": end}
    return best


def unread_chats(chats: list[dict], my_id: str) -> int:
    """Quantos chats têm mensagem de outra pessoa depois da última leitura."""
    n = 0
    for c in chats:
        last = c.get("lastMessagePreview") or {}
        sent = last.get("createdDateTime")
        if not sent or last.get("isDeleted"):
            continue
        sender = ((last.get("from") or {}).get("user") or {}).get("id")
        if sender and sender == my_id:
            continue
        read = (c.get("viewpoint") or {}).get("lastMessageReadDateTime")
        try:
            if read and _parse_utc(sent) <= _parse_utc(read):
                continue
        except ValueError:
            continue
        n += 1
    return n


# ---------- HTTP ----------

def _http(url: str, form: dict | None = None, token: str | None = None,
          headers: dict | None = None) -> dict:
    """GET (form None) ou POST de formulário. Erro do servidor: devolve o JSON com _status."""
    h = {"User-Agent": "MiniClaude", **(headers or {})}
    data = None
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        h["Content-Type"] = "application/x-www-form-urlencoded"
    if token:
        h["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=h, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read() or b"{}")
        except ValueError:
            body = {}
        body["_status"] = e.code
        return body


# ---------- login (código de dispositivo) ----------

class GraphAuth:
    def __init__(self, client_id: Callable[[], str], tenant: Callable[[], str],
                 store: _JsonStore | None = None, http=_http, wall=time.time):
        self.client_id = client_id
        self.tenant = tenant
        self.store = store or token_store()
        self._http = http
        self._wall = wall

    def _url(self, path: str) -> str:
        return LOGIN_URL.format(tenant=self.tenant() or DEFAULT_TENANT) + path

    @staticmethod
    def _raise_for(r: dict) -> None:
        desc = str(r.get("error_description") or r.get("error") or r)
        # AADSTS65001 / 90094 / 90095: precisa de consentimento do administrador
        if any(code in desc for code in ("AADSTS65001", "AADSTS90094", "AADSTS90095")):
            raise NeedsAdmin(desc.splitlines()[0])
        raise AuthError(desc.splitlines()[0])

    def _keep(self, r: dict) -> str:
        if not r.get("access_token"):
            self._raise_for(r)
        tok = {"access_token": r["access_token"],
               "refresh_token": r.get("refresh_token", ""),
               "expires_at": self._wall() + int(r.get("expires_in", 3600)) - 120}
        self.store.save(tok)
        return tok["access_token"]

    def access_token(self) -> str | None:
        """Token válido (renova sozinho). None = precisa fazer login."""
        tok = self.store.load()
        if not tok:
            return None
        if tok.get("expires_at", 0) > self._wall():
            return tok["access_token"]
        if not tok.get("refresh_token"):
            return None
        r = self._http(self._url("/token"), {
            "client_id": self.client_id(), "grant_type": "refresh_token",
            "refresh_token": tok["refresh_token"], "scope": SCOPES})
        if not r.get("access_token"):
            self.store.clear()
            self._raise_for(r)
        return self._keep(r)

    def start_device_login(self) -> dict:
        """Pede o código. Devolve {"user_code", "device_code", "interval", "expires_at"}."""
        r = self._http(self._url("/devicecode"), {"client_id": self.client_id(),
                                                  "scope": SCOPES})
        if not r.get("device_code"):
            self._raise_for(r)
        return {"user_code": r["user_code"], "device_code": r["device_code"],
                "interval": int(r.get("interval", 5)),
                "expires_at": self._wall() + int(r.get("expires_in", 900))}

    def poll_device_login(self, flow: dict) -> str | None:
        """Uma tentativa: token se a pessoa já entrou, None se ainda não."""
        r = self._http(self._url("/token"), {
            "client_id": self.client_id(), "device_code": flow["device_code"],
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
        if r.get("access_token"):
            return self._keep(r)
        err = r.get("error")
        if err == "authorization_pending":
            return None
        if err == "slow_down":
            flow["interval"] += 5
            return None
        self._raise_for(r)
        return None


# ---------- microfone do sistema ----------

class PactlMic:
    """Microfone padrão do PulseAudio/PipeWire (Linux). Sem pactl: available() False."""

    SOURCE = "@DEFAULT_SOURCE@"

    def __init__(self, run=subprocess.run, which=shutil.which):
        self._run = run
        self._exe = which("pactl")

    def available(self) -> bool:
        return self._exe is not None

    def muted(self) -> bool | None:
        if not self._exe:
            return None
        try:
            r = self._run([self._exe, "get-source-mute", self.SOURCE], capture_output=True,
                          text=True, timeout=2)
        except (OSError, subprocess.SubprocessError):
            return None
        out = (r.stdout or "").lower()
        if "yes" in out or "sim" in out:
            return True
        if "no" in out or "não" in out:
            return False
        return None

    def toggle(self) -> None:
        if self._exe:
            self._run([self._exe, "set-source-mute", self.SOURCE, "toggle"],
                      capture_output=True, timeout=2)


def default_mic():
    import sys
    return PactlMic() if sys.platform.startswith("linux") else None


# ---------- estado ----------

class TeamsState:
    """O que o aparelho mostra, já resumido. Thread-safe."""

    def __init__(self, wall=time.time):
        self._lock = threading.Lock()
        self._wall = wall
        self.status = "off"      # ok / cfg / login / admin / err / off
        self.code = ""           # código do login (status "login")
        self.presence = "O"
        self.meeting: dict | None = None
        self.unread = 0
        self.mic: bool | None = None
        self._sent: bytes | None = None

    def set(self, **kw) -> None:
        with self._lock:
            for k, v in kw.items():
                setattr(self, k, v)

    def message(self) -> bytes:
        with self._lock:
            f = {"st": self.status}
            if self.status == "login":
                f["cd"] = self.code
            if self.status == "ok":
                f["pr"] = self.presence
                f["un"] = min(self.unread, 99)
                m = self.meeting
                if m is not None:
                    now = datetime.fromtimestamp(self._wall(), timezone.utc)
                    secs = (m["start"] - now).total_seconds()
                    f["mt"] = ascii_text(m["title"], TITLE_MAX) or "Reuniao"
                    f["mi"] = max(0, -int(-secs // 60))  # minutos até começar, pra cima
                    f["on"] = 1 if secs <= 0 and m["end"] > now else 0
            if self.mic is not None:
                f["mu"] = 1 if self.mic else 0
            return teams_msg(f)

    def take_changed(self) -> bool:
        m = self.message()
        with self._lock:
            changed = m != self._sent
            self._sent = m
        return changed


# ---------- cliente ----------

class TeamsClient:
    """Thread única: login, leituras do Graph em intervalos e comandos do aparelho."""

    def __init__(self, state: TeamsState, auth: GraphAuth, mic=None, http=_http,
                 clock=time.monotonic, wall=time.time):
        self.state = state
        self.auth = auth
        self.mic = mic
        self._http = http
        self.clock = clock
        self._wall = wall
        self.commands: queue.Queue[str] = queue.Queue()
        self._next = {"presence": 0.0, "chats": 0.0, "calendar": 0.0, "mic": 0.0}
        self._me: str | None = None
        self._flow: dict | None = None
        self._flow_next = 0.0
        self._retry_at = 0.0

    def command(self, action: str) -> None:
        self.commands.put(action)

    def _get(self, token: str, path: str, headers: dict | None = None) -> dict:
        r = self._http(GRAPH + path, token=token, headers=headers)
        if r.get("_status") == 401:
            self.auth.store.clear()  # token revogado: login de novo
            raise AuthError("token recusado")
        if "_status" in r:
            raise RuntimeError(f"Graph {path}: {r.get('_status')} {r.get('error')}")
        return r

    def _read_presence(self, token: str) -> None:
        r = self._get(token, "/me/presence")
        self.state.set(presence=presence_code(r.get("availability"), r.get("activity")))

    def _read_calendar(self, token: str) -> None:
        now = datetime.fromtimestamp(self._wall(), timezone.utc)
        q = urllib.parse.urlencode({
            "startDateTime": (now - timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "endDateTime": (now + timedelta(hours=LOOKAHEAD_H)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "$orderby": "start/dateTime", "$top": "25",
            "$select": "subject,start,end,isCancelled,isAllDay,showAs"})
        r = self._get(token, f"/me/calendarView?{q}",
                      headers={"Prefer": 'outlook.timezone="UTC"'})
        self.state.set(meeting=next_meeting(r.get("value", []), now))

    def _read_chats(self, token: str) -> None:
        if self._me is None:
            self._me = self._get(token, "/me?$select=id").get("id", "")
        r = self._get(token, "/me/chats?$expand=lastMessagePreview&$top=50")
        self.state.set(unread=unread_chats(r.get("value", []), self._me))

    def _read_mic(self) -> None:
        if self.mic is not None:
            self.state.set(mic=self.mic.muted())

    def _run_commands(self) -> None:
        while True:
            try:
                a = self.commands.get_nowait()
            except queue.Empty:
                return
            if a == "mute" and self.mic is not None:
                try:
                    self.mic.toggle()
                    log.info("Teams: microfone mudo/ligado pelo aparelho")
                except Exception:
                    log.exception("Teams: não consegui mudar o mudo do microfone")
                self._next["mic"] = 0.0

    def _login_step(self, now: float) -> None:
        """Sem token: pede o código e espera a pessoa entrar."""
        if self._flow is None or self._wall() > self._flow["expires_at"]:
            self._flow = self.auth.start_device_login()
            self._flow_next = now + self._flow["interval"]
            self.state.set(status="login", code=self._flow["user_code"])
            log.info("Teams: entre em %s com o código %s", DEVICE_URL, self._flow["user_code"])
            return
        if now < self._flow_next:
            return
        self._flow_next = now + self._flow["interval"]
        if self.auth.poll_device_login(self._flow):
            self._flow = None
            self.state.set(status="ok", code="")
            self._next = {k: 0.0 for k in self._next}
            log.info("Teams: login feito")

    def step(self) -> None:
        """Uma volta do laço (o teste chama direto)."""
        now = self.clock()
        self._run_commands()
        if now >= self._next["mic"]:
            self._next["mic"] = now + MIC_S
            self._read_mic()
        if now < self._retry_at:
            return
        if not self.auth.client_id():
            self.state.set(status="cfg")
            return
        try:
            token = self.auth.access_token()
            if token is None:
                self._login_step(now)
                return
            self.state.set(status="ok", code="")
            for name, every, fn in (("presence", PRESENCE_S, self._read_presence),
                                    ("chats", CHATS_S, self._read_chats),
                                    ("calendar", CALENDAR_S, self._read_calendar)):
                if now >= self._next[name]:
                    self._next[name] = now + every
                    fn(token)
        except NeedsAdmin as e:
            log.error("Teams: a empresa exige aprovação do administrador (%s)", e)
            self._flow = None
            self.state.set(status="admin")
            self._retry_at = now + 10 * RETRY_S
        except AuthError as e:
            log.warning("Teams: login recusado (%s)", e)
            self._flow = None
            self.state.set(status="err")
            self._retry_at = now + RETRY_S
        except Exception:
            log.exception("Teams: erro lendo o Microsoft Graph")
            self._retry_at = now + RETRY_S

    def run(self, stop: threading.Event) -> None:
        while not stop.is_set():
            self.step()
            stop.wait(0.25)


class TeamsPlugin:
    """O que o PluginHost liga: estado + cliente numa thread."""

    def __init__(self, cfg: dict, start_thread: bool = True):
        self.state = TeamsState()
        auth = GraphAuth(lambda: str(cfg.get("teams_client_id") or ""),
                         lambda: str(cfg.get("teams_tenant") or DEFAULT_TENANT))
        self.client = TeamsClient(self.state, auth, mic=default_mic())
        self._stop = threading.Event()
        self._thread = None
        if start_thread:
            self._thread = threading.Thread(target=self.client.run, args=(self._stop,),
                                            daemon=True, name="teams")
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

