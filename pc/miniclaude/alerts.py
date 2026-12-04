"""Traduz os eventos de gancho do Claude Code em mensagens pro aparelho."""
from __future__ import annotations

import json
import re
import unicodedata

from .protocol import alert_msg, clear_msg, now_msg

WAITING_TYPES = {"permission_prompt", "elicitation_dialog"}


def display_text(text: str) -> str:
    """A fonte do OLED não tem acento: "botão" vira "botao"."""
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


class TitleCache:
    """Nome da sessão (o título do app), gravado no transcript como "custom-title".

    Transcripts chegam a centenas de MB: guarda o offset por arquivo e lê só os
    bytes novos a cada evento (igual ao TokenTally).
    """

    def __init__(self):
        self._offsets: dict[str, int] = {}
        self._titles: dict[str, str] = {}

    def get(self, transcript_path) -> str | None:
        if not isinstance(transcript_path, str) or not transcript_path:
            return None
        offset = self._offsets.get(transcript_path, 0)
        try:
            with open(transcript_path, "rb") as f:
                f.seek(offset)
                data = f.read()
        except OSError:
            return self._titles.get(transcript_path)
        end = data.rfind(b"\n")
        if end >= 0:
            for raw in data[: end + 1].splitlines():
                if b'"custom-title"' not in raw:
                    continue
                try:
                    t = json.loads(raw).get("customTitle")
                except (ValueError, AttributeError):
                    continue
                if isinstance(t, str) and t.strip():
                    self._titles[transcript_path] = t.strip()
            self._offsets[transcript_path] = offset + end + 1
        return self._titles.get(transcript_path)


_titles = TitleCache()


def session_title(transcript_path) -> str | None:
    return _titles.get(transcript_path)


def _name(event: dict) -> str:
    """Nome pra tela: título da sessão sem acento; sem título (ou só emoji), a pasta."""
    title = display_text(session_title(event.get("transcript_path")) or "").strip()
    return title or display_text(_project(event.get("cwd")))


def _project(cwd) -> str:
    if not isinstance(cwd, str) or not cwd.strip():
        return "?"
    parts = [p for p in re.split(r"[\\/]", cwd) if p]
    return parts[-1] if parts else "?"


def handle_hook_event(event: dict) -> list[bytes]:
    sid = event.get("session_id")
    if not isinstance(sid, str) or not sid:
        return []
    name = event.get("hook_event_name")
    if name == "UserPromptSubmit":
        return [clear_msg(sid), now_msg("working")]
    if name == "Stop":
        return [alert_msg("done", _name(event), sid), now_msg("idle")]
    if name == "Notification":
        kind = event.get("notification_type")
        if kind is not None and kind not in WAITING_TYPES:
            return []  # idle_prompt (o Stop já avisou), auth_success, etc.
        return [alert_msg("waiting", _name(event), sid), now_msg("waiting")]
    return []
