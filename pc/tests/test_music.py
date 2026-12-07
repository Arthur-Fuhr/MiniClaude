import json
import threading

from miniclaude import plugins
from miniclaude.config import DEFAULTS
from miniclaude.plugins import PluginHost
from miniclaude.plugins.music import (ARTIST_MAX, TITLE_MAX, MusicState, MusicWatcher, Track,
                                      ascii_text, pick)
from miniclaude.protocol import music_msg

from test_daemon import FakeLink, FakeTally
from miniclaude.daemon import Daemon


def tr(app="Spotify.exe", title="Song", artist="Band", playing=True, pos=10.0, dur=200.0):
    return Track(app=app, title=title, artist=artist, playing=playing, pos_s=pos, dur_s=dur)


# ---------- texto ----------

def test_ascii_text_strips_accents_and_odd_chars():
    assert ascii_text("Prisões onde a morte") == "Prisoes onde a morte"
    assert ascii_text("Ação  —  Coração ♥", 40) == "Acao - Coracao"
    assert ascii_text("ß straße", 40) == "ss strasse"
    assert ascii_text(None) == ""


def test_ascii_text_cuts_long_text():
    assert ascii_text("a" * 100, 10) == "a" * 10
    assert ascii_text("abc def ghi", 8) == "abc def"  # não termina com espaço


# ---------- qual sessão mostrar ----------

def test_pick_prefers_spotify_even_paused():
    chrome = tr(app="Chrome", title="Video", playing=True)
    spot = tr(app="Spotify.exe", playing=False)
    assert pick([chrome, spot]) is spot


def test_pick_spotify_from_store():
    store = tr(app="SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify")
    assert pick([tr(app="Chrome"), store]) is store


def test_pick_falls_back_to_whatever_is_playing():
    paused = tr(app="Chrome", playing=False)
    vlc = tr(app="VLC", playing=True)
    assert pick([paused, vlc]) is vlc
    assert pick([paused]) is None
    assert pick([]) is None


def test_pick_ignores_sessions_without_title():
    assert pick([tr(app="Spotify.exe", title="")]) is None


# ---------- mensagem ----------

def test_music_msg_format():
    m = json.loads(music_msg("Song", "Band", True, 12, 200))
    assert m == {"t": "music", "ti": "Song", "ar": "Band", "p": True, "pos": 12, "dur": 200}
    assert json.loads(music_msg(None)) == {"t": "music"}


def test_state_message_is_ascii_and_short():
    s = MusicState()
    s.update(tr(title="Canção " + "x" * 100, artist="João " + "y" * 100), now=0.0)
    m = json.loads(s.message(0.0))
    assert m["ti"].startswith("Cancao ") and len(m["ti"]) <= TITLE_MAX
    assert m["ar"].startswith("Joao ") and len(m["ar"]) <= ARTIST_MAX
    assert m["ti"].isascii() and m["ar"].isascii()


def test_state_position_runs_while_playing_and_stops_when_paused():
    s = MusicState()
    s.update(tr(pos=10.0, dur=200.0), now=0.0)
    assert json.loads(s.message(5.0))["pos"] == 15
    s.update(tr(pos=195.0, dur=200.0), now=6.0)
    assert json.loads(s.message(14.0))["pos"] == 200  # não passa do fim
    s.update(tr(playing=False, pos=30.0), now=20.0)
    assert json.loads(s.message(30.0))["pos"] == 30


def test_state_without_track_says_nothing_playing():
    s = MusicState()
    assert s.message(0.0) is None  # ainda não leu nada
    s.update(None, now=0.0)
    assert json.loads(s.message(0.0)) == {"t": "music"}


def test_state_goes_quiet_if_reader_stops():
    s = MusicState()
    s.update(tr(), now=0.0)
    assert json.loads(s.message(60.0)) == {"t": "music"}


def test_changed_only_when_something_real_changes():
    s = MusicState()
    s.update(tr(pos=10.0), now=0.0)
    assert s.take_changed() is True
    s.update(tr(pos=11.0), now=1.0)  # só andou: não manda
    assert s.take_changed() is False
    s.update(tr(pos=12.0, playing=False), now=2.0)  # pausou
    assert s.take_changed() is True
    s.update(tr(pos=12.0, playing=False), now=3.0)
    assert s.take_changed() is False
    s.update(tr(title="Outra", pos=0.0), now=4.0)  # trocou de música
    assert s.take_changed() is True
    s.update(tr(title="Outra", pos=90.0), now=5.0)  # pulou pra frente na mesma música
    assert s.take_changed() is True
    s.update(None, now=6.0)
    assert s.take_changed() is True


def test_update_signals_changed_event():
    ev = threading.Event()
    s = MusicState(changed=ev)
    s.update(tr(), now=0.0)
    assert ev.is_set()


# ---------- comandos do aparelho ----------

class FakeBackend:
    def __init__(self, tracks):
        self.tracks = tracks
        self.commands = []

    def read(self):
        return self.tracks

    def command(self, track, action):
        self.commands.append((track.app, action))
        return True


def test_watcher_reads_and_runs_commands_on_chosen_session():
    spot, chrome = tr(app="Spotify.exe", playing=False), tr(app="Chrome")
    be = FakeBackend([chrome, spot])
    st = MusicState()
    w = MusicWatcher(be, st, clock=lambda: 1.0)
    w.poll_once()
    assert json.loads(st.message(1.0))["p"] is False
    w.command("toggle")
    w.command("next")
    w.command("prev")
    w.command("rm -rf")  # desconhecido: ignora
    w.poll_once()
    assert be.commands == [("Spotify.exe", "toggle"), ("Spotify.exe", "next"),
                           ("Spotify.exe", "prev")]


def test_watcher_survives_backend_errors():
    class Broken:
        def read(self):
            raise OSError("caiu")

    st = MusicState()
    w = MusicWatcher(Broken(), st, clock=lambda: 1.0)
    w.poll_once()  # não explode
    assert st.message(1.0) is None


# ---------- plugin ----------

def new_cfg():
    c = dict(DEFAULTS)
    c["plugins"] = []
    return c


def test_install_music_just_enables():
    cfg = new_cfg()
    assert plugins.install(cfg, "music")
    assert "music" in plugins.enabled_ids(cfg)
    assert plugins.status(cfg, "music")[0] is True
    plugins.uninstall(cfg, "music")
    assert plugins.enabled_ids(cfg) == []


def test_host_runs_music_and_routes_device_commands():
    cfg = new_cfg()
    plugins.install(cfg, "music")
    be = FakeBackend([tr()])
    host = PluginHost(cfg, clock=lambda: 3.0, gsi_port=0, music_backend=lambda: be,
                      music_poll_s=0.01)
    host.apply()
    try:
        host._music.poll_once()
        out = [json.loads(m) for m in host.messages(3.0, heartbeat=False)]
        assert out and out[0]["t"] == "music" and out[0]["ti"] == "Song"
        assert host.messages(3.0, heartbeat=False) == []

        d = Daemon(link=FakeLink(), tally=FakeTally(), token_getter=lambda: None,
                   fetch=lambda t: None)
        d.plugins = host
        d.link.incoming = [b'{"t":"media","a":"next"}']
        d.tick(3.0)
        host._music.poll_once()
        assert ("Spotify.exe", "next") in be.commands
        plugins.uninstall(cfg, "music")
        host.apply()
        assert host._music is None
    finally:
        host.stop()


def test_host_without_winrt_does_not_crash():
    cfg = new_cfg()
    plugins.install(cfg, "music")

    def broken():
        raise ImportError("sem winrt")

    host = PluginHost(cfg, gsi_port=0, music_backend=broken)
    host.apply()
    assert host._music is None
    assert host.messages(0.0, heartbeat=True) == []
    host.on_device({"t": "media", "a": "toggle"})  # não explode
    host.stop()


def test_mpris_track_from_properties():
    from miniclaude.plugins.music import mpris_track
    props = {"PlaybackStatus": "Playing", "Position": 30_000_000,
             "Metadata": {"xesam:title": ("s", "Song"), "xesam:artist": ("as", ["A", "B"]),
                          "mpris:length": ("x", 200_000_000)}}
    t = mpris_track("spotify", props)
    assert (t.app, t.title, t.artist, t.playing, t.pos_s, t.dur_s) == \
        ("spotify", "Song", "A, B", True, 30.0, 200.0)


def test_mpris_track_without_title_is_none():
    from miniclaude.plugins.music import mpris_track
    assert mpris_track("vlc", {"PlaybackStatus": "Stopped", "Metadata": {}}) is None
