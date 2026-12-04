"""Plugin CS2: recebe a Game State Integration do jogo e resume pro aparelho.

O CS2 manda um JSON por HTTP (só neste PC) toda vez que algo muda. Aqui só se usa o que é
do próprio jogador (vida, dinheiro...) e do round (fase, bomba). Jogando, o jogo não manda o
tempo da bomba: ele é contado a partir do momento em que ela foi plantada (40 s).
"""
from __future__ import annotations

import hmac
import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable

from ..protocol import cs2_msg
from .cs2_paths import GSI_PORT

log = logging.getLogger(__name__)

BOMB_MS = 40_000
STALE_S = 15  # sem nada do jogo por isso: o app mostra "abra o CS2"
MAX_BODY = 256 * 1024

_PHASES = {"freezetime": "f", "live": "l", "over": "o"}
_BOMB = {"planted": "p", "defused": "d", "exploded": "e"}


def _int(v, lo=0, hi=1 << 30) -> int:
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return 0


class Cs2State:
    """Último estado do jogo, já no formato da mensagem "cs2"."""

    def __init__(self):
        self._lock = threading.Lock()
        self._fields: dict = {}
        self._last_at: float | None = None
        self._planted_at: float | None = None
        self._sent_fields: dict | None = None

    def update(self, p: dict, now: float) -> None:
        with self._lock:
            self._update(p, now)

    def _update(self, p: dict, now: float) -> None:
        me = str((p.get("provider") or {}).get("steamid") or "")
        mp = p.get("map") or {}
        rnd = p.get("round") if isinstance(p.get("round"), dict) else None
        player = p.get("player") or {}
        f = dict(self._fields) or {"hp": 0, "ar": 0, "hm": False, "$": 0, "k": 0, "hs": 0,
                                   "fl": 0, "bn": 0, "tm": "-"}

        if mp.get("phase") == "warmup":
            f["ph"] = "w"
        elif rnd is None:
            f["ph"] = "-"
        else:
            f["ph"] = _PHASES.get(rnd.get("phase"), "-")
        for key, team in (("ct", "team_ct"), ("tt", "team_t")):  # sem o placar: mantém
            if isinstance(mp.get(team), dict) and "score" in mp[team]:
                f[key] = _int(mp[team]["score"])
            else:
                f.setdefault(key, 0)

        st = player.get("state") if isinstance(player.get("state"), dict) else None
        if st is not None and me and str(player.get("steamid")) == me:
            f.update(hp=_int(st.get("health"), hi=100), ar=_int(st.get("armor"), hi=100),
                     hm=bool(st.get("helmet")), **{"$": _int(st.get("money"))},
                     k=_int(st.get("round_kills"), hi=10), hs=_int(st.get("round_killhs"), hi=10),
                     fl=_int(st.get("flashed"), hi=255), bn=_int(st.get("burning"), hi=255))
            team = player.get("team")
            f["tm"] = "C" if team == "CT" else "T" if team == "T" else "-"
        elif st is not None:
            # assistindo outro jogador: eu estou morto; o resto do outro não interessa
            f.update(hp=0, fl=0, bn=0)

        bomb = _BOMB.get(rnd.get("bomb")) if rnd else None
        if bomb == "p":
            if f.get("b") != "p" or self._planted_at is None:
                self._planted_at = now
        else:
            self._planted_at = None
        f["b"] = bomb or "-"

        self._fields = f
        self._last_at = now

    def take_changed(self) -> bool:
        """Mudou algo desde a última vez que perguntaram? (o tempo da bomba não conta)."""
        with self._lock:
            changed = self._fields != self._sent_fields
            self._sent_fields = dict(self._fields)
            return changed

    def message(self, now: float) -> bytes | None:
        with self._lock:
            if self._last_at is None or now - self._last_at > STALE_S:
                return None
            f = dict(self._fields)
            left = None
            if f.get("b") == "p" and self._planted_at is not None:
                left = max(0, BOMB_MS - int(round((now - self._planted_at) * 1000)))
            return cs2_msg(f, left)


def start_gsi_server(on_payload: Callable[[dict], None], token: str,
                     port: int = GSI_PORT) -> ThreadingHTTPServer:
    """Servidorzinho só neste PC (127.0.0.1) que recebe o JSON do CS2."""
    want = token.encode()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if n <= 0 or n > MAX_BODY:
                    raise ValueError
                body = json.loads(self.rfile.read(n))
                if not isinstance(body, dict):
                    raise ValueError
            except ValueError:
                self.send_response(400)
                self.end_headers()
                return
            got = str((body.get("auth") or {}).get("token") or "").encode()
            if not hmac.compare_digest(got, want):
                self.send_response(403)
                self.end_headers()
                return
            try:
                on_payload(body)
            except Exception:
                log.exception("erro lendo o estado do CS2")
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
