"""Traduz os eventos de gancho do Claude Code em mensagens pro aparelho."""
from __future__ import annotations

import re

from .protocol import alert_msg, clear_msg, now_msg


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
    proj = _project(event.get("cwd"))
    if name == "UserPromptSubmit":
        return [clear_msg(sid), now_msg("working")]
    if name == "Stop":
        return [alert_msg("done", proj, sid), now_msg("idle")]
    if name == "Notification":
        if event.get("notification_type") == "idle_prompt":
            return []
        return [alert_msg("waiting", proj, sid), now_msg("waiting")]
    return []
