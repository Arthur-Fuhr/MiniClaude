"""Sessões do Claude Code vistas pelos ganchos: estado de cada uma pra tela Sessões/Agora."""
from __future__ import annotations

from .alerts import WAITING_TYPES, _name

NAME_MAX = 18
EXPIRE_S = 2 * 3600
SHOW = 3


class SessionTracker:
    """Estados: 'w' trabalhando, 'a' esperando você, 'd' pronto, 'i' parado."""

    def __init__(self):
        self._s: dict[str, dict] = {}

    def on_event(self, ev: dict, now: float) -> None:
        sid = ev.get("session_id")
        if not isinstance(sid, str) or not sid:
            return
        name = ev.get("hook_event_name")
        if name == "SessionEnd":
            self._s.pop(sid, None)
            return
        if name == "UserPromptSubmit":
            state = "w"
        elif name == "Stop":
            state = "d"
        elif name == "Notification":
            kind = ev.get("notification_type")
            if kind is not None and kind not in WAITING_TYPES:
                return
            state = "a"
        else:
            return
        cur = self._s.get(sid)
        since = cur["since"] if cur and cur["s"] == state else now
        transcript = ev.get("transcript_path") or (cur or {}).get("transcript")
        self._s[sid] = {"sid": sid, "n": _name(ev)[:NAME_MAX], "s": state, "since": since,
                        "last": now, "transcript": transcript}

    def _alive(self, now: float) -> list[dict]:
        for sid, x in list(self._s.items()):
            if x["s"] in ("d", "i") and now - x["since"] > EXPIRE_S:
                del self._s[sid]
        return sorted(self._s.values(), key=lambda x: x["last"], reverse=True)

    def items(self, now: float) -> list[dict]:
        return [{"n": x["n"], "s": x["s"], "ago": int(now - x["since"])} for x in self._alive(now)[:SHOW]]

    def current(self, now: float) -> dict | None:
        alive = self._alive(now)
        return dict(alive[0]) if alive else None
