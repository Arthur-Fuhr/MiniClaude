"""Plugin Música: mostra no aparelho o que está tocando no PC e obedece pausa / próxima / anterior.

Usa os controles de mídia do próprio sistema (os mesmos das teclas de mídia): no Windows o
GlobalSystemMediaTransportControls, no Linux o MPRIS (D-Bus). Funciona com o Spotify do PC sem
login e sem chave da API do Spotify. Se o
Spotify não estiver aberto, mostra o que estiver tocando (navegador, VLC...).
"""
from __future__ import annotations

import logging
import queue
import re
import threading
import time
import unicodedata
from dataclasses import dataclass, field

from ..protocol import music_msg

log = logging.getLogger(__name__)

TITLE_MAX = 40
ARTIST_MAX = 30
POLL_S = 1.0
AFTER_CMD_S = 0.3   # depois de um comando, lê de novo logo (a tela confirma rápido)
STALE_S = 15        # a leitura parou (erro, Windows travado): o aparelho mostra "abra o Spotify"
JUMP_S = 3          # posição diferente da esperada por mais que isso = pulou na música
ACTIONS = ("toggle", "next", "prev")

_SPECIAL = str.maketrans({"ß": "ss", "—": "-", "–": "-", "‘": "'", "’": "'",
                          "“": '"', "”": '"', "…": "...", "æ": "ae", "Æ": "AE",
                          "ø": "o", "Ø": "O", "đ": "d", "ł": "l", "Ł": "L"})


def ascii_text(s, n: int = 200) -> str:
    """Texto só com letras que a fonte do aparelho tem: sem acento, sem emoji, curto."""
    if not s:
        return ""
    s = unicodedata.normalize("NFKD", str(s).translate(_SPECIAL))
    s = s.encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^\x20-\x7e]", " ", s)
    s = re.sub(r" +", " ", s).strip()
    return s[:n].rstrip()


@dataclass
class Track:
    app: str          # quem está tocando (id do app: "Spotify.exe" no Windows, "spotify" no Linux)
    title: str
    artist: str
    playing: bool
    pos_s: float      # posição na hora da leitura
    dur_s: float      # 0 = o app não diz
    ref: object = field(default=None, compare=False, repr=False)  # sessão do Windows ou nome MPRIS


def _is_spotify(t: Track) -> bool:
    return "spotify" in t.app.lower()


def pick(tracks: list[Track]) -> Track | None:
    """O Spotify se estiver aberto (mesmo pausado); senão o que estiver tocando."""
    tracks = [t for t in tracks if t.title]
    for t in tracks:
        if _is_spotify(t):
            return t
    for t in tracks:
        if t.playing:
            return t
    return None


class MusicState:
    """Última música lida, já no formato da mensagem "music"."""

    def __init__(self, changed: threading.Event | None = None):
        self._lock = threading.Lock()
        self._track: Track | None = None
        self._read_at: float | None = None
        self._dirty = False
        self.changed = changed or threading.Event()

    @staticmethod
    def _key(t: Track | None):
        return None if t is None else (t.title, t.artist, t.playing, round(t.dur_s))

    def _pos(self, now: float) -> float:
        t = self._track
        pos = t.pos_s + (now - self._read_at if t.playing else 0)
        if t.dur_s > 0:
            pos = min(pos, t.dur_s)
        return max(0.0, pos)

    def update(self, track: Track | None, now: float) -> None:
        with self._lock:
            old = self._track
            if self._read_at is None or self._key(old) != self._key(track):
                self._dirty = True
            elif track is not None and abs(self._pos(now) - track.pos_s) > JUMP_S:
                self._dirty = True
            self._track, self._read_at = track, now
        if self._dirty:
            self.changed.set()

    def take_changed(self) -> bool:
        with self._lock:
            d, self._dirty = self._dirty, False
            return d

    def message(self, now: float) -> bytes | None:
        with self._lock:
            if self._read_at is None:
                return None
            if self._track is None or now - self._read_at > STALE_S:
                return music_msg(None)
            t = self._track
            return music_msg(ascii_text(t.title, TITLE_MAX), ascii_text(t.artist, ARTIST_MAX),
                             t.playing, int(self._pos(now)), int(t.dur_s))


class MusicWatcher:
    """Lê o Windows de tempos em tempos (thread própria) e roda os comandos do aparelho."""

    def __init__(self, backend, state: MusicState, clock=time.monotonic, poll_s: float = POLL_S):
        self.backend = backend
        self.state = state
        self.clock = clock
        self.poll_s = poll_s
        self._cmds: queue.Queue[str] = queue.Queue()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def command(self, action) -> None:
        if action in ACTIONS:
            self._cmds.put(action)
            self._wake.set()

    def poll_once(self) -> None:
        try:
            cur = pick(self.backend.read())
        except Exception:
            log.debug("música: erro lendo o Windows", exc_info=True)
            return
        ran = False
        while True:
            try:
                action = self._cmds.get_nowait()
            except queue.Empty:
                break
            if cur is None:
                continue
            try:
                self.backend.command(cur, action)
                log.info("música: %s (%s)", action, cur.app)
                ran = True
            except Exception:
                log.exception("música: o comando %s falhou", action)
        if ran:
            return  # lê de novo daqui a pouco, já com o resultado
        self.state.update(cur, self.clock())

    def start(self) -> None:
        def run():
            while not self._stop.is_set():
                self.poll_once()
                woke = self._wake.wait(self.poll_s)
                self._wake.clear()
                if woke and not self._stop.is_set():
                    self.poll_once()  # roda o comando já
                    self._stop.wait(AFTER_CMD_S)
        self._thread = threading.Thread(target=run, name="music", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()


class WindowsMedia:
    """Controles de mídia do Windows (GlobalSystemMediaTransportControlsSessionManager)."""

    PLAYING = 4  # GlobalSystemMediaTransportControlsSessionPlaybackStatus.PLAYING

    def __init__(self):
        import asyncio
        from winrt.windows.media.control import \
            GlobalSystemMediaTransportControlsSessionManager as Manager
        self._loop = asyncio.new_event_loop()
        self._Manager = Manager
        self._mgr = None

    def _run(self, aw):
        return self._loop.run_until_complete(self._wrap(aw))

    @staticmethod
    async def _wrap(aw):
        return await aw

    def read(self) -> list[Track]:
        from datetime import datetime, timezone
        if self._mgr is None:
            self._mgr = self._run(self._Manager.request_async())
        out = []
        for s in self._mgr.get_sessions():
            try:
                props = self._run(s.try_get_media_properties_async())
                info = s.get_playback_info()
                tl = s.get_timeline_properties()
            except Exception:
                continue
            if props is None:
                continue
            playing = int(info.playback_status) == self.PLAYING
            pos = tl.position.total_seconds() if tl else 0.0
            dur = (tl.end_time - tl.start_time).total_seconds() if tl else 0.0
            if playing and tl is not None and tl.last_updated_time.year > 2000:
                pos += (datetime.now(timezone.utc) - tl.last_updated_time).total_seconds()
            if dur > 0:
                pos = min(pos, dur)
            out.append(Track(app=s.source_app_user_model_id or "", title=props.title or "",
                             artist=props.artist or props.album_artist or "", playing=playing,
                             pos_s=max(0.0, pos), dur_s=max(0.0, dur), ref=s))
        return out

    def command(self, track: Track, action: str) -> bool:
        s = track.ref
        fn = {"toggle": s.try_toggle_play_pause_async, "next": s.try_skip_next_async,
              "prev": s.try_skip_previous_async}[action]
        return bool(self._run(fn()))


class MprisMedia:
    """Linux: players que falam MPRIS no D-Bus da sessão (Spotify, Firefox, Chrome, VLC...)."""

    PREFIX = "org.mpris.MediaPlayer2."
    PATH = "/org/mpris/MediaPlayer2"
    PLAYER = "org.mpris.MediaPlayer2.Player"

    def __init__(self, conn=None):
        if conn is None:
            from jeepney.io.blocking import open_dbus_connection
            conn = open_dbus_connection("SESSION")
        self._conn = conn

    def _call(self, dest: str, path: str, iface: str, method: str, sig: str | None = None,
              body: tuple = ()):
        from jeepney import DBusAddress, new_method_call
        from jeepney.low_level import MessageType
        msg = new_method_call(DBusAddress(path, bus_name=dest, interface=iface), method, sig, body)
        reply = self._conn.send_and_get_reply(msg, timeout=1.0)
        if reply.header.message_type == MessageType.error:
            raise RuntimeError(f"{method}: {reply.body}")
        return reply.body

    def _names(self) -> list[str]:
        (names,) = self._call("org.freedesktop.DBus", "/org/freedesktop/DBus",
                              "org.freedesktop.DBus", "ListNames")
        return sorted(n for n in names if n.startswith(self.PREFIX))

    def read(self) -> list[Track]:
        out = []
        for name in self._names():
            try:
                (props,) = self._call(name, self.PATH, "org.freedesktop.DBus.Properties",
                                      "GetAll", "s", (self.PLAYER,))
            except Exception:
                continue
            props = {k: v[1] for k, v in props.items()}  # variantes: (assinatura, valor)
            track = mpris_track(name[len(self.PREFIX):], props)
            if track is not None:
                track.ref = name
                out.append(track)
        return out

    def command(self, track: Track, action: str) -> bool:
        method = {"toggle": "PlayPause", "next": "Next", "prev": "Previous"}[action]
        self._call(track.ref, self.PATH, self.PLAYER, method)
        return True


def mpris_track(app: str, props: dict) -> Track | None:
    """Uma faixa a partir das propriedades MPRIS (Metadata, PlaybackStatus, Position)."""
    meta = {k: v[1] if isinstance(v, tuple) else v
            for k, v in (props.get("Metadata") or {}).items()}
    title = meta.get("xesam:title") or ""
    if not title:
        return None
    artist = meta.get("xesam:artist") or meta.get("xesam:albumArtist") or ""
    if isinstance(artist, (list, tuple)):
        artist = ", ".join(str(a) for a in artist)
    dur = (meta.get("mpris:length") or 0) / 1e6
    pos = (props.get("Position") or 0) / 1e6
    if dur > 0:
        pos = min(pos, dur)
    return Track(app=app, title=str(title), artist=str(artist),
                 playing=props.get("PlaybackStatus") == "Playing",
                 pos_s=max(0.0, pos), dur_s=max(0.0, dur))


def default_backend():
    import sys
    return WindowsMedia() if sys.platform == "win32" else MprisMedia()
