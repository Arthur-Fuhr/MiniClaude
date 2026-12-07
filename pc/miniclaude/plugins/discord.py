"""Plugin Discord: canal de voz, quem está falando e mudo/surdo, pelo RPC oficial do Discord.

Como funciona: o Discord aberto no PC tem um "cano" local (\\\\?\\pipe\\discord-ipc-0 no Windows,
o socket $XDG_RUNTIME_DIR/discord-ipc-0 no Linux) onde
programas do próprio PC conversam com ele. Pra ler a call e mudar o mudo, o Discord exige um
app criado pela própria pessoa no Developer Portal (Client ID e Client Secret) e que ela
autorize uma vez na janelinha que o Discord abre. Uso pessoal: o dono do app já é "testador",
não precisa de aprovação do Discord. Nada de token da conta nem self-bot.

Pro aparelho só vão o nome do canal, nomes curtos, quem fala e mudo/surdo (mensagem "dc").
Client Secret e tokens ficam só no PC.

Atenção (regra do Discord): quem muda o mudo pelo RPC "segura" as configurações de voz; quando
o MiniClaude fecha, o Discord volta o mudo/surdo pro que era antes.
"""
from __future__ import annotations

import json
import logging
import queue
import struct
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Callable

from ..protocol import discord_msg

log = logging.getLogger(__name__)

TOKEN_URL = "https://discord.com/api/oauth2/token"
REDIRECT_URI = "http://localhost"
SCOPES = ["rpc", "rpc.voice.read", "rpc.voice.write"]
PORTAL_URL = "https://discord.com/developers/applications"
MAX_USERS = 6
NAME_LEN = 10
CHANNEL_LEN = 20
RETRY_S = 5
CALL_TIMEOUT_S = 10
AUTHORIZE_TIMEOUT_S = 120  # a pessoa tem que clicar em "Autorizar" no Discord

_CHANNEL_EVENTS = ("VOICE_STATE_CREATE", "VOICE_STATE_UPDATE", "VOICE_STATE_DELETE",
                   "SPEAKING_START", "SPEAKING_STOP")


class NeedsSetup(Exception):
    """Sem Client ID / Secret: a pessoa precisa configurar na janela Apps."""


class AuthError(Exception):
    """O Discord recusou (Client ID/Secret errado, autorização negada...)."""


class RpcError(Exception):
    pass


# ---------- textos pro aparelho ----------

def clean_text(s: str | None, n: int) -> str:
    """Só letras que a fonte do aparelho tem: tira acento e emoji, junta espaços, corta em n."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(ch for ch in s if 32 <= ord(ch) < 127)
    return " ".join(s.split())[:n].strip()


def short_name(nick: str | None, user: dict | None) -> str:
    user = user or {}
    for cand in (nick, user.get("global_name"), user.get("username")):
        t = clean_text(cand, NAME_LEN)
        if t:
            return t
    return "?"


# ---------- frames do IPC ----------
# Cada frame: opcode (uint32 LE) + tamanho (uint32 LE) + JSON. 0 = handshake, 1 = frame.

def encode_frame(op: int, obj: dict) -> bytes:
    body = json.dumps(obj, separators=(",", ":")).encode("utf-8")
    return struct.pack("<II", op, len(body)) + body


class PipeTransport:
    """Cano local do Discord no Windows. recv() espera no máximo timeout s (não trava o envio)."""

    def __init__(self, f):
        self._f = f

    @classmethod
    def connect(cls) -> "PipeTransport":
        last = None
        for i in range(10):
            try:
                return cls(open(rf"\\?\pipe\discord-ipc-{i}", "r+b", buffering=0))
            except OSError as e:
                last = e
        raise ConnectionError(f"Discord não está aberto ({last})")

    def send(self, op: int, obj: dict) -> None:
        self._f.write(encode_frame(op, obj))

    def _available(self) -> int:
        import ctypes
        import msvcrt
        from ctypes import wintypes
        avail = wintypes.DWORD(0)
        h = msvcrt.get_osfhandle(self._f.fileno())
        ok = ctypes.windll.kernel32.PeekNamedPipe(wintypes.HANDLE(h), None, 0, None,
                                                  ctypes.byref(avail), None)
        if not ok:
            raise ConnectionError("o Discord fechou a conexão")
        return avail.value

    def _read(self, n: int) -> bytes:
        out = b""
        while len(out) < n:
            chunk = self._f.read(n - len(out))
            if not chunk:
                raise ConnectionError("o Discord fechou a conexão")
            out += chunk
        return out

    def recv(self, timeout: float) -> tuple[int, dict] | None:
        end = time.monotonic() + timeout
        while self._available() < 8:
            if time.monotonic() >= end:
                return None
            time.sleep(0.02)
        op, n = struct.unpack("<II", self._read(8))
        return op, json.loads(self._read(n))

    def close(self) -> None:
        try:
            self._f.close()
        except OSError:
            pass


# ---------- token salvo no PC ----------

class TokenStore:
    def __init__(self, path: Path | None = None):
        if path is None:
            from .. import paths
            path = paths.app_dir() / "discord_token.json"
        self.path = Path(path)

    def load(self) -> dict | None:
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) and d.get("access_token") else None
        except (OSError, ValueError):
            return None

    def save(self, tok: dict) -> None:
        self.path.write_text(json.dumps(tok), encoding="utf-8")

    def clear(self) -> None:
        try:
            self.path.unlink()
        except OSError:
            pass


def _http_post(url: str, form: dict) -> dict:
    req = urllib.request.Request(url, data=urllib.parse.urlencode(form).encode(), method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded",
                                          "User-Agent": "MiniClaude"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise AuthError(f"Discord recusou ({e.code})") from e


# ---------- estado ----------

class DiscordState:
    """O que o aparelho mostra, já resumido. Thread-safe."""

    def __init__(self):
        self._lock = threading.Lock()
        self._status = "off"
        self._mute = False
        self._deaf = False
        self._channel: dict | None = None  # {"id", "name"}
        self._users: dict[str, str] = {}   # id -> nome curto (na ordem em que entraram)
        self._speaking: set[str] = set()
        self._sent: bytes | None = None

    def set_status(self, st: str) -> None:
        with self._lock:
            self._status = st

    @property
    def status(self) -> str:
        return self._status

    def set_settings(self, mute=None, deaf=None) -> None:
        with self._lock:
            if mute is not None:
                self._mute = bool(mute)
            if deaf is not None:
                self._deaf = bool(deaf)

    @property
    def mute(self) -> bool:
        return self._mute

    @property
    def deaf(self) -> bool:
        return self._deaf

    @property
    def channel_id(self) -> str | None:
        return self._channel["id"] if self._channel else None

    def set_channel(self, ch: dict | None) -> None:
        with self._lock:
            self._users = {}
            self._speaking = set()
            if not ch:
                self._channel = None
                return
            self._channel = {"id": str(ch.get("id")), "name": clean_text(ch.get("name"), CHANNEL_LEN)}
            for vs in ch.get("voice_states") or []:
                self._put_user(vs)

    def _put_user(self, vs: dict) -> None:
        user = vs.get("user") or {}
        uid = str(user.get("id") or "")
        if uid:
            self._users[uid] = short_name(vs.get("nick"), user)

    def voice_state(self, evt: str, data: dict) -> None:
        with self._lock:
            if evt == "VOICE_STATE_DELETE":
                uid = str((data.get("user") or {}).get("id") or "")
                self._users.pop(uid, None)
                self._speaking.discard(uid)
            else:
                self._put_user(data)

    def speaking(self, uid, on: bool) -> None:
        with self._lock:
            uid = str(uid)
            if on:
                self._speaking.add(uid)
            else:
                self._speaking.discard(uid)

    def _fields(self) -> dict:
        if self._status != "ok":
            return {"st": self._status}
        f = {"st": "ok"}
        if self._channel:
            f["ch"] = self._channel["name"]
        f["mu"] = self._mute
        f["de"] = self._deaf
        if self._channel:
            ids = list(self._users)
            talking = [i for i in ids if i in self._speaking]
            order = talking + [i for i in ids if i not in self._speaking]
            f["us"] = [self._users[i] for i in order[:MAX_USERS]]
            f["sp"] = min(len(talking), MAX_USERS)  # os primeiros sp estão falando
            if len(ids) > MAX_USERS:
                f["n"] = len(ids)
        return f

    def message(self) -> bytes:
        with self._lock:
            return discord_msg(self._fields())

    def take_changed(self) -> bool:
        m = self.message()
        with self._lock:
            changed = m != self._sent
            self._sent = m
            return changed


def unix_socket_paths(environ=None) -> list[str]:
    """Onde o Discord do Linux deixa o socket: normal, Flatpak, Snap e Vesktop."""
    import os
    environ = os.environ if environ is None else environ
    bases = []
    for var in ("XDG_RUNTIME_DIR", "TMPDIR", "TMP", "TEMP"):
        if environ.get(var) and environ[var] not in bases:
            bases.append(environ[var])
    bases.append("/tmp")
    subdirs = ("", "app/com.discordapp.Discord", "app/com.discordapp.DiscordCanary",
               "snap.discord", "snap.discord-canary", ".flatpak/dev.vencord.Vesktop/xdg-run")
    return [str(Path(b, sd, f"discord-ipc-{i}")) for i in range(10) for b in bases for sd in subdirs]


class UnixTransport:
    """Socket local do Discord no Linux. recv() espera no máximo timeout s."""

    def __init__(self, sock):
        self._s = sock
        self._buf = b""

    @classmethod
    def connect(cls, paths: list[str] | None = None) -> "UnixTransport":
        import socket
        last = None
        for p in paths if paths is not None else unix_socket_paths():
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                s.connect(p)
                return cls(s)
            except OSError as e:
                s.close()
                last = e
        raise ConnectionError(f"Discord não está aberto ({last})")

    def send(self, op: int, obj: dict) -> None:
        self._s.sendall(encode_frame(op, obj))

    def _fill(self, n: int, end: float) -> bool:
        import select
        while len(self._buf) < n:
            left = end - time.monotonic()
            if left <= 0:
                return False
            r, _, _ = select.select([self._s], [], [], left)
            if not r:
                return False
            chunk = self._s.recv(65536)
            if not chunk:
                raise ConnectionError("o Discord fechou a conexão")
            self._buf += chunk
        return True

    def recv(self, timeout: float) -> tuple[int, dict] | None:
        end = time.monotonic() + timeout
        if not self._fill(8, end):
            return None
        op, n = struct.unpack("<II", self._buf[:8])
        # o cabeçalho chegou: o resto vem logo, espera sem o limite curto
        self._fill(8 + n, time.monotonic() + CALL_TIMEOUT_S)
        if len(self._buf) < 8 + n:
            raise ConnectionError("o Discord mandou uma mensagem pela metade")
        body, self._buf = self._buf[8:8 + n], self._buf[8 + n:]
        return op, json.loads(body)

    def close(self) -> None:
        try:
            self._s.close()
        except OSError:
            pass


def default_connect():
    import sys
    return (PipeTransport if sys.platform == "win32" else UnixTransport).connect()


# ---------- cliente RPC ----------

class DiscordClient:
    """Conversa com o Discord do PC. run() fica tentando de novo enquanto o plugin está ligado.

    Tudo numa thread só: espera frames com timeout curto e, entre eles, faz os comandos do
    aparelho (fila commands).
    """

    def __init__(self, state: DiscordState, creds: Callable[[], tuple[str, str]],
                 tokens: TokenStore | None = None, connect=default_connect,
                 http_post=_http_post, wall=time.time):
        self.state = state
        self.creds = creds
        self.tokens = tokens or TokenStore()
        self._connect = connect
        self._post = http_post
        self._wall = wall
        self.commands: queue.Queue[str] = queue.Queue()
        self._t = None
        self.changed = threading.Event()

    # chamado pelo aparelho (outra thread)
    def command(self, action: str) -> None:
        self.commands.put(action)

    # ----- baixo nível -----

    def _call(self, cmd: str, args: dict | None = None, evt: str | None = None,
              timeout: float = CALL_TIMEOUT_S):
        nonce = uuid.uuid4().hex
        payload = {"cmd": cmd, "nonce": nonce}
        if args is not None:
            payload["args"] = args
        if evt is not None:
            payload["evt"] = evt
        self._t.send(1, payload)
        end = time.monotonic() + timeout
        while True:
            left = end - time.monotonic()
            if left <= 0:
                raise RpcError(f"{cmd}: o Discord não respondeu")
            fr = self._t.recv(min(left, 0.5))
            if fr is None:
                continue
            op, obj = fr
            if op == 2:
                raise ConnectionError("o Discord fechou a conexão")
            if obj.get("nonce") == nonce:
                if obj.get("evt") == "ERROR":
                    d = obj.get("data") or {}
                    raise RpcError(f"{cmd}: {d.get('code')} {d.get('message')}")
                return obj.get("data")
            self._dispatch(obj)

    def _dispatch(self, obj: dict) -> None:
        if obj.get("cmd") != "DISPATCH":
            return
        evt, data = obj.get("evt"), obj.get("data") or {}
        if evt in ("VOICE_STATE_CREATE", "VOICE_STATE_UPDATE", "VOICE_STATE_DELETE"):
            self.state.voice_state(evt, data)
        elif evt in ("SPEAKING_START", "SPEAKING_STOP"):
            self.state.speaking(data.get("user_id"), evt == "SPEAKING_START")
        elif evt == "VOICE_SETTINGS_UPDATE":
            if "mute" in data or "deaf" in data:
                self.state.set_settings(data.get("mute"), data.get("deaf"))
            else:
                self._pending.append("settings")
        elif evt == "VOICE_CHANNEL_SELECT":
            self._pending.append("channel")
        else:
            return
        self.changed.set()

    # ----- autorização -----

    def _token_from(self, resp: dict) -> dict:
        if not resp.get("access_token"):
            raise AuthError("o Discord não mandou o token")
        tok = {"access_token": resp["access_token"],
               "refresh_token": resp.get("refresh_token", ""),
               "expires_at": self._wall() + float(resp.get("expires_in") or 0)}
        self.tokens.save(tok)
        return tok

    def _exchange(self, cid: str, secret: str, **form) -> dict:
        return self._token_from(self._post(TOKEN_URL, {"client_id": cid, "client_secret": secret,
                                                       **form}))

    def _authorize(self, cid: str, secret: str) -> dict:
        self.state.set_status("auth")
        self.changed.set()
        log.info("Discord: pedindo autorização (o Discord mostra uma janelinha)")
        try:
            # pelo IPC o redirect_uri vai só na troca do código; no AUTHORIZE o Discord usa o
            # primeiro Redirect cadastrado no app (com response_type, senão ele reclama)
            data = self._call("AUTHORIZE", {"client_id": cid, "scopes": SCOPES,
                                            "response_type": "code"},
                              timeout=AUTHORIZE_TIMEOUT_S)
        except RpcError as e:
            if "redirect_uri" in str(e):
                # o app do Developer Portal está sem Redirect: o Discord recusa mesmo com "Autorizar"
                raise AuthError(f"o seu app no Discord Developer Portal está sem Redirect. Em "
                                f"OAuth2 > Redirects, adicione {REDIRECT_URI}, clique em Save "
                                f"Changes e reabra o MiniClaude ({e})") from e
            raise
        return self._exchange(cid, secret, grant_type="authorization_code",
                              code=(data or {}).get("code", ""), redirect_uri=REDIRECT_URI)

    def _login(self, cid: str, secret: str) -> None:
        tok = self.tokens.load()
        if tok and tok.get("expires_at", 0) - 60 < self._wall():
            try:
                tok = self._exchange(cid, secret, grant_type="refresh_token",
                                     refresh_token=tok.get("refresh_token", ""))
            except Exception:
                log.info("Discord: não deu pra renovar o token, autorizando de novo")
                tok = None
        if tok:
            try:
                self._call("AUTHENTICATE", {"access_token": tok["access_token"]})
                return
            except RpcError:
                log.info("Discord: token salvo não vale mais, autorizando de novo")
                self.tokens.clear()
        tok = self._authorize(cid, secret)
        self._call("AUTHENTICATE", {"access_token": tok["access_token"]})

    # ----- canal -----

    def _load_settings(self) -> None:
        d = self._call("GET_VOICE_SETTINGS") or {}
        self.state.set_settings(d.get("mute"), d.get("deaf"))

    def _load_channel(self) -> None:
        old = self.state.channel_id
        ch = self._call("GET_SELECTED_VOICE_CHANNEL")
        new = str(ch["id"]) if ch else None
        if old and old != new:
            for evt in _CHANNEL_EVENTS:
                try:
                    self._call("UNSUBSCRIBE", {"channel_id": old}, evt=evt)
                except RpcError:
                    pass
        self.state.set_channel(ch)
        if new and new != old:
            for evt in _CHANNEL_EVENTS:
                self._call("SUBSCRIBE", {"channel_id": new}, evt=evt)
        self.changed.set()

    # ----- ciclo -----

    def setup(self) -> None:
        """Conecta, autoriza e assina os eventos. Levanta NeedsSetup / AuthError / outros."""
        self._pending: list[str] = []
        cid, secret = self.creds()
        if not cid or not secret:
            self.state.set_status("cfg")
            self.changed.set()
            raise NeedsSetup()
        self._t = self._connect()
        self._t.send(0, {"v": 1, "client_id": cid})
        ready = self._t.recv(CALL_TIMEOUT_S)
        if ready is None or ready[0] == 2:
            raise ConnectionError(f"o Discord recusou a conexão: {ready and ready[1]}")
        try:
            self._login(cid, secret)
        except (RpcError, AuthError) as e:
            self.state.set_status("err")
            self.changed.set()
            raise AuthError(str(e)) from e
        self._load_settings()
        for evt in ("VOICE_SETTINGS_UPDATE", "VOICE_CHANNEL_SELECT"):
            self._call("SUBSCRIBE", evt=evt)
        self.state.set_status("ok")
        self._load_channel()
        log.info("Discord: conectado")

    def step(self, timeout: float = 0.2) -> None:
        """Um pedaço do ciclo: comandos do aparelho, eventos e o que ficou pendente."""
        while True:
            try:
                a = self.commands.get_nowait()
            except queue.Empty:
                break
            if a == "mute":
                self._toggle(mute=not (self.state.mute or self.state.deaf))
            elif a == "deaf":
                self._toggle(deaf=not self.state.deaf)
        fr = self._t.recv(timeout)
        while fr is not None:
            if fr[0] == 2:
                raise ConnectionError("o Discord fechou a conexão")
            self._dispatch(fr[1])
            fr = self._t.recv(0)
        while self._pending:
            p = self._pending.pop(0)
            if p == "settings":
                self._load_settings()
            elif p == "channel":
                self._load_channel()

    def _toggle(self, **args) -> None:
        if "mute" in args and self.state.deaf and not args["mute"]:
            args["deaf"] = False  # desmutar estando surdo: sai dos dois (igual ao Discord)
        d = self._call("SET_VOICE_SETTINGS", args) or {}
        self.state.set_settings(d.get("mute", args.get("mute")), d.get("deaf", args.get("deaf")))
        self.changed.set()

    def close(self) -> None:
        if self._t is not None:
            self._t.close()
            self._t = None

    def run(self, stop: threading.Event) -> None:
        while not stop.is_set():
            try:
                self.setup()
                while not stop.is_set():
                    self.step()
            except NeedsSetup:
                pass
            except AuthError as e:
                log.warning("Discord: autorização falhou: %s", e)
            except Exception as e:
                if self.state.status not in ("cfg", "err"):
                    self.state.set_status("off")
                self.changed.set()
                log.debug("Discord: sem conexão (%s)", e)
            finally:
                self.close()
            # sem Discord / sem configuração / recusou: tenta de novo daqui a pouco
            stop.wait(RETRY_S if self.state.status != "err" else 300)  # recusou: não fica abrindo janelinha
            if self.state.status == "err":
                self.state.set_status("off")


class DiscordPlugin:
    """O que o PluginHost liga: estado + cliente numa thread."""

    def __init__(self, cfg: dict, start_thread: bool = True):
        self.state = DiscordState()
        self.client = DiscordClient(self.state, lambda: (str(cfg.get("discord_client_id") or ""),
                                                         str(cfg.get("discord_client_secret") or "")))
        self._stop = threading.Event()
        self._thread = None
        if start_thread:
            self._thread = threading.Thread(target=self.client.run, args=(self._stop,),
                                            daemon=True, name="discord")
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
