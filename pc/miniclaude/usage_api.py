"""Porcentagem do limite do plano (5h e semanal).

Usa o endpoint OAuth NÃO documentado que a tela de Uso do Claude usa.
Pode mudar sem aviso: qualquer falha vira None e a tela mostra "--%".
Nunca registrar o token em log.
"""
from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

USAGE_URL = "https://api.anthropic.com/api/oauth/usage"


@dataclass
class Limits:
    h5: int | None
    wk: int | None
    reset_5h_s: int | None


def read_oauth_token(claude_dir: Path) -> str | None:
    try:
        d = json.loads((Path(claude_dir) / ".credentials.json").read_text(encoding="utf-8"))
        tok = d["claudeAiOauth"]["accessToken"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return tok if isinstance(tok, str) and tok else None


def _util(block) -> int | None:
    try:
        return round(float(block["utilization"]))
    except (KeyError, TypeError, ValueError):
        return None


def parse_usage(payload: dict, now: datetime) -> Limits:
    five = payload.get("five_hour")
    reset = None
    try:
        at = datetime.fromisoformat(five["resets_at"].replace("Z", "+00:00"))
        reset = max(0, int((at - now).total_seconds()))
    except (KeyError, TypeError, ValueError, AttributeError):
        pass
    return Limits(h5=_util(five), wk=_util(payload.get("seven_day")), reset_5h_s=reset)


def fetch_limits(token: str, timeout: float = 5.0) -> Limits | None:
    req = urllib.request.Request(USAGE_URL, headers={
        "Authorization": f"Bearer {token}",
        "anthropic-beta": "oauth-2025-04-20",
        "User-Agent": "miniclaude/0.1",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            payload = json.loads(r.read())
    except Exception:
        return None
    if not isinstance(payload, dict):
        return None
    return parse_usage(payload, datetime.now(timezone.utc))
