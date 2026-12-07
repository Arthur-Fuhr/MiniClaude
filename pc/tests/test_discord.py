import json
import struct
import sys

import pytest

from miniclaude import plugins
from miniclaude.config import DEFAULTS, load_config, save_config
from miniclaude.plugins import PluginError, PluginHost
from miniclaude.plugins import discord as dc
from miniclaude.plugins.discord import DiscordClient, DiscordState, TokenStore


def new_cfg(**kw):
    c = dict(DEFAULTS)
    c["plugins"] = []
    c.update(kw)
    return c


def msg(state: DiscordState) -> dict:
    return json.loads(state.message())


# ---------- nomes curtos ----------

def test_short_name_prefers_nick_and_strips_accents_and_emoji():
    assert dc.short_name("João Pedro", {"username": "jp"}) == "Joao Pedro"
    assert dc.short_name(None, {"username": "ana_b", "global_name": "Ana 🌸"}) == "Ana"
    assert dc.short_name("", {"username": "beto"}) == "beto"
    assert dc.short_name("Um nome comprido demais", {}) == "Um nome co"
    assert dc.short_name("🎮", {"username": "zé"}) == "ze"
    assert dc.short_name(None, {}) == "?"


def test_channel_name_is_ascii_and_short():
    assert dc.clean_text("🔊 Sala de Reunião", 20) == "Sala de Reuniao"


# ---------- frames do IPC ----------

def test_frame_roundtrip():
    raw = dc.encode_frame(1, {"cmd": "X", "nonce": "1"})
    op, n = struct.unpack("<II", raw[:8])
    assert op == 1 and n == len(raw) - 8
    assert json.loads(raw[8:]) == {"cmd": "X", "nonce": "1"}


# ---------- estado que vai pro aparelho ----------

def test_state_off_until_connected():
    s = DiscordState()
    assert msg(s) == {"t": "dc", "st": "off"}


def test_state_in_call_with_speakers_first():
    s = DiscordState()
    s.set_status("ok")
    s.set_settings(mute=True, deaf=False)
    s.set_channel({"id": "9", "name": "🔊 Geral", "voice_states": [
        {"nick": "Ana", "user": {"id": "1", "username": "ana"}},
        {"nick": None, "user": {"id": "2", "username": "beto"}},
        {"nick": "Caio", "user": {"id": "3", "username": "caio"}},
    ]})
    s.speaking("3", True)
    m = msg(s)
    assert m == {"t": "dc", "st": "ok", "ch": "Geral", "mu": True, "de": False,
                 "us": ["Caio", "Ana", "beto"], "sp": 1}
    s.speaking("3", False)
    s.speaking("2", True)
    assert msg(s)["us"] == ["beto", "Ana", "Caio"]
    assert msg(s)["sp"] == 1


def test_state_out_of_call_has_no_channel():
    s = DiscordState()
    s.set_status("ok")
    s.set_settings(mute=False, deaf=False)
    s.set_channel(None)
    assert msg(s) == {"t": "dc", "st": "ok", "mu": False, "de": False}


def test_voice_state_events_add_update_remove():
    s = DiscordState()
    s.set_status("ok")
    s.set_channel({"id": "9", "name": "Geral", "voice_states": []})
    s.voice_state("VOICE_STATE_CREATE", {"nick": "Ana", "user": {"id": "1", "username": "a"}})
    s.voice_state("VOICE_STATE_CREATE", {"nick": "Bia", "user": {"id": "2", "username": "b"}})
    s.voice_state("VOICE_STATE_UPDATE", {"nick": "Aninha", "user": {"id": "1", "username": "a"}})
    assert msg(s)["us"] == ["Aninha", "Bia"]
    s.speaking("2", True)
    s.voice_state("VOICE_STATE_DELETE", {"user": {"id": "2"}})
    assert msg(s)["us"] == ["Aninha"]
    assert msg(s)["sp"] == 0


def test_many_users_are_capped():
    s = DiscordState()
    s.set_status("ok")
    s.set_channel({"id": "9", "name": "G", "voice_states": [
        {"nick": f"P{i}", "user": {"id": str(i)}} for i in range(12)]})
    m = msg(s)
    assert len(m["us"]) == dc.MAX_USERS
    assert m["n"] == 12  # quantos tem de verdade
    assert len(s.message()) < 300  # cabe folgado na linha de 512 do aparelho


def test_take_changed():
    s = DiscordState()
    assert s.take_changed() is True
    assert s.take_changed() is False
    s.set_status("ok")
    assert s.take_changed() is True
    s.set_settings(mute=True, deaf=False)
    assert s.take_changed() is True
    s.set_settings(mute=True, deaf=False)
    assert s.take_changed() is False


def test_message_never_has_secrets():
    s = DiscordState()
    s.set_status("ok")
    out = s.message().decode()
    for word in ("token", "secret", "client"):
        assert word not in out


# ---------- cliente IPC com um Discord de mentira ----------

class FakeDiscord:
    """Responde aos comandos como o Discord. self.sent = comandos recebidos."""

    def __init__(self, authorized=True, channel=None):
        self.sent = []
        self.inbox = [(1, {"cmd": "DISPATCH", "evt": "READY", "data": {"v": 1}})]
        self.channel = channel
        self.mute = False
        self.deaf = False
        self.authorized = authorized
        self.closed = False

    def send(self, op, obj):
        if op == 0:
            return
        self.sent.append(obj)
        cmd, args, nonce = obj["cmd"], obj.get("args", {}), obj.get("nonce")
        data, evt = {}, None
        if cmd == "AUTHENTICATE":
            if args["access_token"] != "good":
                data, evt = {"code": 4009, "message": "Invalid token"}, "ERROR"
            else:
                data = {"user": {"id": "1"}}
        elif cmd == "AUTHORIZE":
            data = {"code": "abc"}
        elif cmd == "GET_VOICE_SETTINGS":
            data = {"mute": self.mute, "deaf": self.deaf}
        elif cmd == "SET_VOICE_SETTINGS":
            self.mute = args.get("mute", self.mute)
            self.deaf = args.get("deaf", self.deaf)
            data = {"mute": self.mute, "deaf": self.deaf}
        elif cmd == "GET_SELECTED_VOICE_CHANNEL":
            data = self.channel
        self.inbox.append((1, {"cmd": cmd, "nonce": nonce, "evt": evt, "data": data}))

    def recv(self, timeout):
        return self.inbox.pop(0) if self.inbox else None

    def push_event(self, evt, data):
        self.inbox.append((1, {"cmd": "DISPATCH", "evt": evt, "data": data}))

    def close(self):
        self.closed = True


class MemTokens:
    def __init__(self, tok=None):
        self.tok = tok

    def load(self):
        return self.tok

    def save(self, t):
        self.tok = t


def make_client(fake, tokens=None, post=None, creds=("123", "s3cret")):
    state = DiscordState()
    calls = []

    def fake_post(url, form):
        calls.append((url, form))
        return {"access_token": "good", "refresh_token": "r2", "expires_in": 600}

    c = DiscordClient(state, lambda: creds, tokens or MemTokens(), connect=lambda: fake,
                      http_post=post or fake_post, wall=lambda: 1000.0)
    return c, state, calls


CHAN = {"id": "9", "name": "Geral", "voice_states": [
    {"nick": "Ana", "user": {"id": "1", "username": "ana"}}]}


def test_client_with_saved_token_subscribes_to_channel():
    fake = FakeDiscord(channel=CHAN)
    c, state, calls = make_client(fake, MemTokens({"access_token": "good",
                                                   "refresh_token": "r", "expires_at": 5000}))
    c.setup()
    assert calls == []  # token salvo ainda vale: nem passa pelo Discord na internet
    cmds = [(x["cmd"], x.get("evt"), x.get("args")) for x in fake.sent]
    assert ("AUTHENTICATE", None, {"access_token": "good"}) in cmds
    assert ("SUBSCRIBE", "SPEAKING_START", {"channel_id": "9"}) in cmds
    assert ("SUBSCRIBE", "VOICE_STATE_CREATE", {"channel_id": "9"}) in cmds
    assert ("SUBSCRIBE", "VOICE_CHANNEL_SELECT", None) in cmds
    assert msg(state)["ch"] == "Geral"
    assert msg(state)["st"] == "ok"


def test_client_first_time_asks_authorization_and_saves_token():
    fake = FakeDiscord()
    tokens = MemTokens()
    c, state, calls = make_client(fake, tokens)
    c.setup()
    auth = next(x for x in fake.sent if x["cmd"] == "AUTHORIZE")
    assert auth["args"]["client_id"] == "123"
    assert set(auth["args"]["scopes"]) == {"rpc", "rpc.voice.read", "rpc.voice.write"}
    assert auth["args"]["response_type"] == "code"
    assert "redirect_uri" not in auth["args"]  # pelo IPC o Discord recusa o redirect_uri aqui
    url, form = calls[0]
    assert url == dc.TOKEN_URL
    assert form["redirect_uri"] == dc.REDIRECT_URI
    assert form["grant_type"] == "authorization_code" and form["code"] == "abc"
    assert form["client_secret"] == "s3cret"
    assert tokens.tok["access_token"] == "good"
    assert tokens.tok["expires_at"] == 1600.0
    assert msg(state) == {"t": "dc", "st": "ok", "mu": False, "de": False}


def test_client_missing_redirect_explains_the_portal_fix():
    class NoRedirect(FakeDiscord):
        def send(self, op, obj):
            if op == 1 and obj["cmd"] == "AUTHORIZE":
                self.sent.append(obj)
                self.inbox.append((1, {"cmd": "AUTHORIZE", "nonce": obj["nonce"], "evt": "ERROR",
                                       "data": {"code": 5000, "message": 'OAuth2 Error: invalid_request: '
                                                'Missing "redirect_uri" in request.'}}))
                return
            super().send(op, obj)

    c, state, calls = make_client(NoRedirect())
    with pytest.raises(dc.AuthError) as e:
        c.setup()
    assert "Redirects" in str(e.value) and dc.REDIRECT_URI in str(e.value)
    assert calls == []  # nem tenta trocar o código
    assert msg(state)["st"] == "err"


def test_client_expired_token_is_refreshed():
    fake = FakeDiscord()
    tokens = MemTokens({"access_token": "old", "refresh_token": "r", "expires_at": 10})
    c, state, calls = make_client(fake, tokens)
    c.setup()
    assert calls[0][1]["grant_type"] == "refresh_token"
    assert calls[0][1]["refresh_token"] == "r"
    assert not any(x["cmd"] == "AUTHORIZE" for x in fake.sent)
    assert tokens.tok["refresh_token"] == "r2"


def test_client_without_credentials_reports_cfg():
    fake = FakeDiscord()
    c, state, _ = make_client(fake, creds=("", ""))
    with pytest.raises(dc.NeedsSetup):
        c.setup()
    assert msg(state)["st"] == "cfg"


def test_device_commands_toggle_mute_and_deaf():
    fake = FakeDiscord(channel=CHAN)
    c, state, _ = make_client(fake, MemTokens({"access_token": "good", "expires_at": 5000}))
    c.setup()
    c.command("mute")
    c.step(0)
    assert fake.mute is True
    assert msg(state)["mu"] is True
    c.command("mute")
    c.step(0)
    assert fake.mute is False
    c.command("deaf")
    c.step(0)
    assert fake.deaf is True
    assert msg(state)["de"] is True
    c.command("rm -rf")  # qualquer outra coisa é ignorada
    c.step(0)
    assert sum(1 for x in fake.sent if x["cmd"] == "SET_VOICE_SETTINGS") == 3


def test_events_update_state():
    fake = FakeDiscord(channel=CHAN)
    c, state, _ = make_client(fake, MemTokens({"access_token": "good", "expires_at": 5000}))
    c.setup()
    fake.push_event("SPEAKING_START", {"user_id": "1", "channel_id": "9"})
    fake.push_event("VOICE_SETTINGS_UPDATE", {"mute": True, "deaf": True})
    c.step(0)
    m = msg(state)
    assert m["sp"] == 1 and m["mu"] is True and m["de"] is True


def test_leaving_and_joining_channel_resubscribes():
    fake = FakeDiscord(channel=CHAN)
    c, state, _ = make_client(fake, MemTokens({"access_token": "good", "expires_at": 5000}))
    c.setup()
    fake.channel = None
    fake.push_event("VOICE_CHANNEL_SELECT", {"channel_id": None})
    c.step(0)
    assert "ch" not in msg(state)
    assert ("UNSUBSCRIBE", "SPEAKING_START") in [(x["cmd"], x.get("evt")) for x in fake.sent]
    fake.channel = {"id": "7", "name": "Jogo", "voice_states": []}
    fake.push_event("VOICE_CHANNEL_SELECT", {"channel_id": "7"})
    c.step(0)
    assert msg(state)["ch"] == "Jogo"
    assert ("SUBSCRIBE", "SPEAKING_STOP", {"channel_id": "7"}) in [
        (x["cmd"], x.get("evt"), x.get("args")) for x in fake.sent]


# ---------- token salvo e config ----------

def test_token_store_roundtrip(tmp_path):
    t = TokenStore(tmp_path / "dc.json")
    assert t.load() is None
    t.save({"access_token": "a", "refresh_token": "b", "expires_at": 1.0})
    assert t.load()["refresh_token"] == "b"
    t.clear()
    assert t.load() is None


def test_config_keeps_discord_credentials(tmp_path):
    p = tmp_path / "c.toml"
    cfg = new_cfg(discord_client_id="123", discord_client_secret='a"b')
    save_config(p, cfg)
    back = load_config(p)
    assert back["discord_client_id"] == "123"
    assert back["discord_client_secret"] == 'a"b'


# ---------- plugin na lista de apps ----------

def test_install_discord_needs_credentials():
    cfg = new_cfg()
    with pytest.raises(PluginError):
        plugins.install(cfg, "discord")
    assert plugins.enabled_ids(cfg) == []
    assert "Configurar" in plugins.status(cfg, "discord")[1]


def test_install_and_uninstall_discord():
    cfg = new_cfg(discord_client_id="123", discord_client_secret="s")
    plugins.install(cfg, "discord")
    assert plugins.enabled_ids(cfg) == ["discord"]
    assert plugins.status(cfg, "discord")[0] is True
    plugins.uninstall(cfg, "discord")
    assert plugins.enabled_ids(cfg) == []


def test_host_routes_device_command_to_discord():
    cfg = new_cfg(discord_client_id="123", discord_client_secret="s", plugins=["discord"])
    host = PluginHost(cfg, start_threads=False)
    host.apply()
    assert host._discord is not None
    host.on_device({"t": "dc", "a": "mute"})
    assert host._discord.client.commands.get_nowait() == "mute"
    out = [json.loads(m) for m in host.messages(0, True)]
    assert {"t": "dc", "st": "off"} in out
    cfg["plugins"] = []
    host.apply()
    assert host._discord is None
    assert host.messages(0, True) == []


def test_set_credentials_validates_and_resets_token(tmp_path):
    cfg = new_cfg()
    with pytest.raises(PluginError):
        plugins.set_discord_credentials(cfg, "abc", "x" * 32)
    with pytest.raises(PluginError):
        plugins.set_discord_credentials(cfg, "123", "curto")
    TokenStore().save({"access_token": "velho"})
    plugins.set_discord_credentials(cfg, " 123 ", "x" * 32 + " ")
    assert cfg["discord_client_id"] == "123" and cfg["discord_client_secret"] == "x" * 32
    assert TokenStore().load() is None  # app novo: autoriza de novo
    assert plugins.status(cfg, "discord") == (False, "Configurado. Clique em Instalar.")


def test_daemon_passes_device_command_to_plugins():
    from miniclaude.daemon import Daemon
    from test_daemon import FakeLink, FakeTally

    got = []

    class Host:
        def on_device(self, m):
            got.append(m)

        def apps_message(self):
            return b'{"t":"apps","on":[]}\n'

        def messages(self, now, beat):
            return []

    link = FakeLink()
    d = Daemon(link, FakeTally(), lambda: None, lambda tok: None)
    d.plugins = Host()
    link.incoming = [b'{"t":"dc","a":"mute"}\n']
    d.tick(0)
    assert got == [{"t": "dc", "a": "mute"}]


def test_unix_socket_paths_include_runtime_dir_and_flatpak():
    from miniclaude.plugins.discord import unix_socket_paths
    ps = unix_socket_paths({"XDG_RUNTIME_DIR": "/run/user/1000"})
    assert ps[0] == "/run/user/1000/discord-ipc-0"
    assert "/run/user/1000/app/com.discordapp.Discord/discord-ipc-0" in ps
    assert "/tmp/discord-ipc-9" in ps


@pytest.mark.skipif(sys.platform == "win32", reason="socket unix")
def test_unix_transport_frames_and_timeout():
    import socket
    from miniclaude.plugins.discord import UnixTransport, encode_frame
    a, b = socket.socketpair()
    t = UnixTransport(a)
    assert t.recv(0.05) is None
    frame = encode_frame(1, {"cmd": "X"})
    b.sendall(frame[:5])
    assert t.recv(0.05) is None          # cabeçalho pela metade: espera mais
    b.sendall(frame[5:] + encode_frame(1, {"cmd": "Y"}))
    assert t.recv(1) == (1, {"cmd": "X"})
    assert t.recv(1) == (1, {"cmd": "Y"})
    t.send(0, {"v": 1})
    assert b.recv(100) == encode_frame(0, {"v": 1})
    b.close()
    with pytest.raises(ConnectionError):
        t.recv(1)
    t.close()
