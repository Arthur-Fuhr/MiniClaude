"""Mensagens trocadas com o ESP32: um JSON compacto por linha."""
from __future__ import annotations

import json
from typing import Literal

PROJ_MAX = 24
SID_LEN = 8


def _encode(obj: dict) -> bytes:
    return (json.dumps(obj, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def usage_msg(h5: int | None, wk: int | None, tok: int, rst: int | None, nl: bool = False) -> bytes:
    msg = {"t": "usage", "h5": h5, "wk": wk, "tok": tok, "rst": rst}
    if nl:
        msg["nl"] = True  # sem login do Claude: o aparelho mostra como conectar
    return _encode(msg)


def alert_msg(kind: Literal["done", "waiting"], proj: str, sid: str) -> bytes:
    return _encode({"t": "alert", "kind": kind, "proj": proj[:PROJ_MAX], "sid": sid[:SID_LEN]})


def clear_msg(sid: str) -> bytes:
    return _encode({"t": "clear", "sid": sid[:SID_LEN]})


def now_msg(state: Literal["working", "idle", "waiting"], n: str | None = None,
            act: str | None = None, since: int | None = None) -> bytes:
    msg = {"t": "now", "state": state}
    for k, v in (("n", n), ("act", act), ("since", since)):
        if v is not None:
            msg[k] = v
    return _encode(msg)


def sessions_msg(items: list[dict]) -> bytes:
    return _encode({"t": "sessions", "items": items})


def pace_msg(l1: str, l2: str, l3: str, warn: bool = False) -> bytes:
    msg = {"t": "pace", "l1": l1, "l2": l2, "l3": l3}
    if warn:
        msg["warn"] = True  # bate 100% em menos de 30 min: o aparelho pisca a previsão
    return _encode(msg)


def time_msg(epoch: int, tz: int) -> bytes:
    return _encode({"t": "time", "epoch": epoch, "tz": tz})


def accounts_msg(items: list[tuple[str, str]], active: str | None) -> bytes:
    """Contas pro item "Conta" das Configurações: só id e nome curto (nunca token)."""
    return _encode({"t": "accts", "items": [{"id": i, "n": n} for i, n in items], "a": active})


def renew_msg(window: Literal["5h", "wk"]) -> bytes:
    """O limite (5h ou semanal) acabou de renovar: o aparelho dá um bip."""
    return _encode({"t": "renew", "w": window})


def apps_msg(on: list[str]) -> bytes:
    """Apps opcionais instalados no PC (ex.: ["cs2"]): o menu do aparelho só mostra esses."""
    return _encode({"t": "apps", "on": list(on)})


def cs2_msg(fields: dict, left_ms: int | None) -> bytes:
    """Estado do CS2 (campos curtos, ver plugins/cs2.py). left = ms até a bomba explodir."""
    msg = {"t": "cs2", **fields}
    if left_ms is not None:
        msg["left"] = left_ms
    return _encode(msg)


def music_msg(title: str | None, artist: str = "", playing: bool = False, pos_s: int = 0,
              dur_s: int = 0) -> bytes:
    """O que está tocando no PC (plugins/music.py). title None = nada tocando.
    pos/dur em segundos (dur 0 = o player não diz)."""
    if title is None:
        return _encode({"t": "music"})
    return _encode({"t": "music", "ti": title, "ar": artist, "p": bool(playing), "pos": int(pos_s),
                    "dur": int(dur_s)})

def discord_msg(fields: dict) -> bytes:
    """Call do Discord (ver plugins/discord.py): st, ch, mu, de, us, sp, n. Nunca token."""
    return _encode({"t": "dc", **fields})


def teams_msg(fields: dict) -> bytes:
    """Teams (ver plugins/teams.py): st, cd, pr, un, mt, mi, on, mu. Nunca token nem mensagem."""
    return _encode({"t": "tm", **fields})


def perm_msg(fields: dict) -> bytes:
    """Pedido de permissão do Claude Code (ver permission.py): id, tool, txt, s; ou id + end."""
    return _encode({"t": "perm", **fields})


def ask_msg(fields: dict) -> bytes:
    """Pergunta de múltipla escolha do Claude (uma por vez): id, i, n, q, h, m, o, s; ou id + end."""
    return _encode({"t": "ask", **fields})


def weather_msg(fields: dict) -> bytes:
    """Clima (ver plugins/weather.py): c, tp, fl, ic, dy, hi, lo, pp, h."""
    return _encode({"t": "wx", **fields})


def ha_msg(fields: dict) -> bytes:
    """Casa / Home Assistant (ver plugins/homeassistant.py): st e it [[nome, tipo, estado]]."""
    return _encode({"t": "ha", **fields})


def parse_device_line(line: bytes) -> dict | None:
    try:
        obj = json.loads(line.decode("utf-8").strip())
    except (UnicodeDecodeError, ValueError):
        return None
    if isinstance(obj, dict) and "t" in obj:
        return obj
    return None
