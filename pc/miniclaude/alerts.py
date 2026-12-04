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


def session_title(transcript_path) -> str | None:
    """Nome da sessão (o título do app), gravado no transcript como "custom-title"."""
    if not isinstance(transcript_path, str) or not transcript_path:
        return None
    title = None
    try:
        with open(transcript_path, "rb") as f:
            for raw in f:
                if b'"custom-title"' not in raw:
                    continue
                try:
                    t = json.loads(raw).get("customTitle")
                except ValueError:
                    continue
                if isinstance(t, str) and t.strip():
                    title = t.strip()
    except OSError:
        return None
    return title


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
    proj = display_text(session_title(event.get("transcript_path")) or _project(event.get("cwd")))
    if name == "UserPromptSubmit":
        return [clear_msg(sid), now_msg("working")]
    if name == "Stop":
        return [alert_msg("done", proj, sid), now_msg("idle")]
    if name == "Notification":
        kind = event.get("notification_type")
        if kind is not None and kind not in WAITING_TYPES:
            return []  # idle_prompt (o Stop já avisou), auth_success, etc.
        return [alert_msg("waiting", proj, sid), now_msg("waiting")]
    return []
