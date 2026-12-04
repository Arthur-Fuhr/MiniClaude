"""Porcentagem do limite do plano (5h e semanal).

Usa o endpoint OAuth NÃO documentado que a tela de Uso do Claude usa.
Pode mudar sem aviso: qualquer falha vira None e a tela mostra "--%".
Nunca registrar o token em log.
"""
from __future__ import annotations

import json
import logging
import os
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
log = logging.getLogger(__name__)


@dataclass
class Limits:
    h5: int | None
    wk: int | None
    reset_5h_s: int | None
    # extras pra tela Ritmo (fora da comparação, pra não mudar o que já existia)
    h5_precise: float | None = field(default=None, compare=False)
    reset_5h_at: float | None = field(default=None, compare=False)
    wk_reset_at: float | None = field(default=None, compare=False)


def read_oauth_token(claude_dir: Path) -> str | None:
    try:
        d = json.loads((Path(claude_dir) / ".credentials.json").read_text(encoding="utf-8"))
        tok = d["claudeAiOauth"]["accessToken"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return tok if isinstance(tok, str) and tok else None


# Mesmos valores que o Claude Code de terminal usa pra renovar o login.
TOKEN_URL = "https://platform.claude.com/v1/oauth/token"
CLIENT_ID = "9d1c250a-e61b-44d9-88ed-5944d1962f5e"
REFRESH_MARGIN_S = 300
RETRY_AFTER_FAIL_S = 300


def _post_json(url: str, body: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": "miniclaude/0.1"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


class TokenStore:
    """Lê o login do Claude Code e renova quando está pra expirar.

    O refresh token muda a cada renovação, então o novo é gravado de volta no
    mesmo arquivo (de forma atômica, preservando o resto) pra o `claude` de
    terminal continuar funcionando.
    """

    def __init__(self, claude_dir: Path, post=_post_json, now=None):
        import time
        self.path = Path(claude_dir) / ".credentials.json"
        self.post = post
        self.now = now or time.time
        self._next_try = 0.0

    def _read(self) -> dict | None:
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return d if isinstance(d, dict) and isinstance(d.get("claudeAiOauth"), dict) else None

    def get(self) -> str | None:
        d = self._read()
        if d is None:
            return None
        o = d["claudeAiOauth"]
        token = o.get("accessToken") or None
        left = (o.get("expiresAt") or 0) / 1000 - self.now()
        if left > REFRESH_MARGIN_S:
            return token
        if self.now() >= self._next_try and self._refresh(d):
            return self._read()["claudeAiOauth"]["accessToken"]
        return token if left > 0 else None

    def _refresh(self, d: dict) -> bool:
        o = d["claudeAiOauth"]
        body = {"grant_type": "refresh_token", "refresh_token": o.get("refreshToken"),
                "client_id": CLIENT_ID, "scope": " ".join(o.get("scopes") or [])}
        try:
            r = self.post(TOKEN_URL, body)
            acc, exp = r["access_token"], float(r["expires_in"])
        except Exception:
            self._next_try = self.now() + RETRY_AFTER_FAIL_S
            log.warning("não consegui renovar o login do Claude (tento de novo em 5 min)")
            return False
        o["accessToken"] = acc
        o["refreshToken"] = r.get("refresh_token") or o.get("refreshToken")
        o["expiresAt"] = int((self.now() + exp) * 1000)
        tmp = self.path.with_name(self.path.name + ".miniclaude-tmp")
        tmp.write_text(json.dumps(d, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)
        log.info("login do Claude renovado")
        return True


def _util(block) -> int | None:
    try:
        return round(float(block["utilization"]))
    except (KeyError, TypeError, ValueError):
        return None


def parse_usage(payload: dict, now: datetime) -> Limits:
    five = payload.get("five_hour")
    week = payload.get("seven_day")
    reset_at = _epoch(five)
    reset = max(0, int(reset_at - now.timestamp())) if reset_at is not None else None
    precise = None
    try:
        precise = float(five.get("utilization_precise", five["utilization"]))
    except (KeyError, TypeError, ValueError, AttributeError):
        pass
    return Limits(h5=_util(five), wk=_util(week), reset_5h_s=reset, h5_precise=precise,
                  reset_5h_at=reset_at, wk_reset_at=_epoch(week))


def _epoch(block) -> float | None:
    try:
        return datetime.fromisoformat(block["resets_at"].replace("Z", "+00:00")).timestamp()
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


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
